# Checking Policies on Code, Previews, and Live Resources

Infrastructure as Code (IaC) helps teams describe and modify infrastructure through code, yet a syntactically valid configuration does not necessarily satisfy an organization's security, operational, or compliance requirements. A module might provision servers while opening administrative ports to the Internet; a plan might be valid while granting overly broad IAM permissions; or a deployed resource might be modified directly afterward and no longer meet the original standard.

**Policy enforcement is the practice of translating organizational requirements into testable rules and applying them at appropriate points in the infrastructure lifecycle.** Policies can inspect IaC source code before plan generation, evaluate proposed actions in a plan, prevent certain changes during deployment, or continuously check existing resources. Checking across multiple layers helps catch issues early and maintain compliance after deployment.

In the DEVOPS_IAC_FUNDAMENTALS module, policy enforcement supports describing desired state, reviewing change plans, managing secrets, and integrating CI/CD safely. A sound workflow must clearly define which rules are mandatory, which are advisory only, who has authority to approve exceptions, and what evidence is retained for auditing.

## What Is Infrastructure Policy?

Infrastructure policy is the set of requirements and constraints that resources, configurations, or deployment activities must follow. Policies may stem from security standards, regulatory requirements, platform architecture, cost rules, or internal operational processes.

Examples:

- Production servers may only be deployed in approved regions.
- Administrative ports must not be open to the entire Internet.
- Volumes and databases must enable encryption according to organizational standards.
- Service accounts may only be granted necessary permissions.
- Resources must have valid `Environment`, `Owner`, and `CostCenter` tags.
- Server images must come from an approved registry or image catalog.
- Buckets storing sensitive data must not be public.
- Resources containing data must have appropriate backup and retention policies.
- Production changes must go through review and approval by the owning team.

A policy must be concrete enough to test. “Infrastructure must be secure” is not yet an enforceable rule. “Production security groups must not allow TCP/22 from `0.0.0.0/0` or `::/0`” has clear conditions and can be checked automatically.

## Three Checkpoints in the IaC Lifecycle

Policies can be evaluated at three main layers. Each layer sees a different kind of information and has its own limitations.

| Checkpoint | Input | Can Detect | Limitations |
|---|---|---|---|
| IaC source code | HCL, YAML, JSON, modules, and variables | Risky configurations, hardcoded secrets, missing required attributes, unapproved module sources | Final provider-computed values or actual live resources may not yet be known |
| Preview (plan) | Change plan and before/after resource data | Create/update/replace/destroy actions, permission changes, network, encryption, and resource scope | Values may remain unknown until apply; plans do not reflect systems outside provider/state scope |
| Live resources | Cloud APIs, inventory, configuration services, or clusters | Post-deployment drift, manual changes, runtime configurations, and resources outside IaC | Has latency, depends on read permissions and platform observability |

```mermaid
flowchart TD
    A[IaC code and modules] --> B[Code checks and static policy]
    B --> C[Terraform plan or preview]
    C --> D[Policy evaluation on plan]
    D --> E{Allowed to deploy?}
    E -- No --> F[Fix code or request exception]
    F --> A
    E -- Yes --> G[Approval and apply]
    G --> H[Live resources]
    H --> I[Continuous compliance checks]
    I --> J{Compliant with policy?}
    J -- No --> K[Alert, investigate, and remediate]
    J -- Yes --> L[Periodic monitoring]
    K --> L
```

Code checks find issues early and cheaply. Plan checks evaluate the specific actions the tool intends to perform. Live resource checks confirm post-deployment state and detect drift. The three layers complement one another; no single layer should be treated as a complete replacement for the other two.

## Checking Policies on IaC Source Code

Source code checks typically run in pull requests before infrastructure access credentials are needed. Tools can parse HCL, YAML, JSON, Dockerfiles, Kubernetes manifests, or cloud configuration templates to find non-compliant setups.

Common rule categories:

- **Security:** prohibit public storage, require encryption, restrict network ports, detect secrets, and control IAM.
- **Architecture:** allow only approved regions, instance types, images, providers, or modules.
- **Operations:** require health checks, backups, logging, monitoring, and ownership tags.
- **Cost:** restrict expensive resource types, sizes, or resource counts per environment.
- **Code governance:** require version constraints, trusted module sources, and no unpinned dependency references.

Common tools:

| Tool | Common Role |
|---|---|
| Checkov | Scans IaC and cloud configurations against security rule sets, supporting multiple formats |
| Trivy config | Analyzes IaC, container, and deployment configurations for security issues |
| TFLint | Checks errors, conventions, and Terraform/provider-specific issues |
| OPA and Conftest | Evaluates configuration data or plans using policies written in Rego |
| Terraform Sentinel | Policy as code integrated with compatible Terraform Cloud/Enterprise workflows |
| Cloud-native policy tools | Enforces organizational boundaries or governance rules at the cloud platform level |

Tools differ in rule sets and levels of support. Verify tool versions, input formats, resource coverage, and rule quality before putting them into mandatory pipelines. A scanner reporting “pass” does not prove the configuration meets every internal policy if the rule set does not cover that requirement.

### Example Code Check Using Scanners

A pipeline can run basic steps:

```bash
terraform fmt -check -recursive
terraform init -backend=false -lockfile=readonly
terraform validate
checkov -d . --framework terraform
tflint --recursive
```

The commands above illustrate integrating formatting, validation, scanning, and linting. Production configurations must pin tool versions, plugins, and rule bundles; `terraform init -backend=false` suits certain code-checking steps that do not need backend access, though projects may require different init configurations for specific modules or providers.

Code scanning should run quickly and without production credentials whenever possible. For pull requests from forks or untrusted sources, do not expose deployment secrets just to run scanners. Static checks can generally run in a low-privilege sandbox.

## Checking Policies on the Plan

Source code shows how the configuration is written, whereas the plan shows what actions Terraform expects to take after reconciling the code against state and providers. Therefore, plan-level policies can evaluate things static code scanning cannot know, such as which resources will be replaced, which attributes are about to change, and which account or region the resources reside in.

Terraform can export a plan to JSON for analysis by a policy engine:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

The JSON plan contains configuration details, resource changes, and associated values. This file can contain sensitive data or infrastructure details; protect it as a sensitive artifact, do not commit it to Git, and do not expose it in logs.

A workflow using Conftest might look like:

```bash
conftest test tfplan.json --policy policy/
```

Conftest evaluates the JSON input using Rego policies in the specified directory. Policies must be written to match the exact Terraform plan JSON structure and the OPA/Rego version used by the pipeline.

### Example Policy Denying SSH Open to the Internet

The following Rego example illustrates finding security groups in the `resource_changes` section of a plan and denying ingress rules that open TCP/22 to global IPv4 or IPv6:

```rego
package terraform.security

deny contains message if {
  some resource in input.resource_changes
  resource.type == "aws_security_group"
  resource.change.after != null
  some rule in resource.change.after.ingress
  rule.from_port <= 22
  rule.to_port >= 22
  (
    "0.0.0.0/0" in object.get(rule, "cidr_blocks", [])
    or
    "::/0" in object.get(rule, "ipv6_cidr_blocks", [])
  )
  message := sprintf("%s allows SSH from any address", [resource.address])
}
```

This is an illustrative modern Rego policy example. In real environments, test against plan JSON generated by the active provider version, including cases where `ingress` or CIDR lists do not exist. Also inspect standalone rule resources if the provider expresses ingress through separate resources, and do not assume a single policy covers every network configuration pattern.

Policies can be extended to check:

- Whether `actions` in `change` include `delete` or `replace` on protected resources.
- Whether resources are located in approved regions or accounts.
- Whether IAM policies contain wildcard permissions or overly broad administrative rights.
- Whether storage resources enable encryption and public access blocks.
- Whether production resources have required tags, backups, and logging.
- Whether changes remove security controls or downgrade current protection levels.

Plan policies should evaluate both the post-change state (`after`) and the action type. Checking only the final configuration can miss dangerous destroy or replace operations. Conversely, checking only the action without checking new attributes is insufficient to evaluate security.

## Checking Policies on Live Resources

After apply, resources can be modified by operators, controllers, cloud services, or other tools. Plan checks in pipelines cannot catch every change that occurs afterward. Therefore, a mechanism to inspect actual state is needed.

Common data sources:

- Cloud asset inventories or APIs to query resources and attributes.
- Cloud configuration compliance services, such as AWS Config, Azure Policy, or Google Cloud Organization Policy/Asset Inventory depending on capabilities.
- Audit logs to identify the principal and API call that modified a resource.
- CSPM (Cloud Security Posture Management) tools to aggregate risky configurations across multiple accounts.
- Kubernetes admission controllers and continuous compliance scanners to inspect workloads being created or currently running.
- Periodic drift scans using Terraform plan or dedicated tools.

Checking live resources requires distinguishing between **preventive controls** and **detective controls**:

- A preventive control blocks a non-compliant change at the moment the request is sent to the API or admission endpoint.
- A detective control observes state and detects violations after a resource has been created or modified.

For example, a cloud organization policy can reject creating a resource in an unapproved region. A periodic scanner can discover legacy resources already existing in that region. Both mechanisms serve different moments in time.

## Policy as Code: Managing Policies as Code

Policy as Code is the practice of expressing policies in a language or structure that can be checked automatically, managed in Git, and modified through review workflows similar to application code or IaC.

A policy should have:

- **Identifier:** a unique code or name, e.g., `NET-SSH-001`.
- **Purpose:** which risk or requirement needs control and why it exists.
- **Scope:** applicable resource types, environments, accounts, or workload groups.
- **Conditions:** clear expressions determining pass, deny, warn, or exception.
- **Severity:** critical, high, medium, or low based on impact.
- **Message:** description of the violation and how to fix it so developers can take action.
- **Owner:** the team responsible for maintaining the rule.
- **Versioning and tests:** change history, positive/negative test cases, and deployment evidence.

Example directory structure:

```text
policy/
  terraform/
    security/
      ssh_ingress.rego
      storage_encryption.rego
    governance/
      approved_regions.rego
      required_tags.rego
  tests/
    fixtures/
      allowed-plan.json
      denied-public-ssh-plan.json
  exceptions/
    approved-exceptions.yml
```

This is an illustrative layout. Shared policies can be organized in a platform repository or a dedicated repository. What matters is that policy bundles are versioned, have owners, and can trace back to the exact version that evaluated a specific plan.

### Testing Policies

Policies can also have bugs. An overly broad rule can block valid workloads; a rule missing conditions can let dangerous configurations slip through. Test at least:

- Valid cases must be accepted.
- Violating cases must be denied or warned at the proper level.
- Missing, `null`, unknown values, or varying resource structures are handled safely.
- Resources outside policy scope are not mistakenly flagged.
- Schema changes from providers or IaC tools do not silently invalidate rules.
- Violation messages clearly identify the resource, attribute, and remediation guidance.

When upgrading OPA, Conftest, Sentinel, or scanners, re-run the policy test suite and representative fixtures. Do not update the engine in production pipelines without verifying compatibility with the policy bundle.

## Enforcement Levels: Deny, Warn, and Exception

Not every rule needs to block the pipeline. Enforcement levels should be based on risk and policy maturity.

| Result | Meaning | Usage |
|---|---|---|
| Deny / Block | Change is not permitted to proceed | Critical violations, mandatory requirements, or clearly identified risks |
| Warn | Allows proceeding while recording the issue | Rules being rolled out, low risks, or situations needing adjustment time |
| Informational | Provides information for improvement | Optimization hints, metadata, or non-mandatory recommendations |
| Exception | Permits a specific case under control | Valid need with justification, owner, approval, and expiration |

A mature workflow can start in audit mode to measure violation counts, then gradually shift clear rules to deny. Do not leave warnings indefinite for critical security requirements because teams will become accustomed to ignoring alerts.

### Managing Exceptions

Exceptions are a controlled part of governance, not an arbitrary way to disable policies. An exception should record:

- Policy ID and exempted resource or scope.
- Business or technical justification.
- Accountable owner.
- Approver according to risk level.
- Compensating controls or additional restrictions.
- Start date and expiration date.
- Ticket/change reference and supporting evidence.

For example, a test machine needs SSH open from a bastion IP range during a migration window. The exception must be scoped to that exact resource, that exact CIDR, have an expiration date, and be closed when the migration finishes. Do not create account-wide or indefinite exceptions just to keep pipelines unblocked.

Pipelines should verify expiration dates and exception scope. When an exception expires, the policy resumes normal enforcement and any remaining violation must be flagged. Exception history must be retained for auditing.

## Integrating Policy Tools with Terraform

There are multiple ways to place policies into a Terraform workflow:

### Pre-Plan Checks

Run format, validate, lint, and scanners on source code. This step catches syntax errors, risky configurations, and violations detectable from code without needing to read state.

### Post-Plan Checks

Export plan JSON and run the policy engine. This is where resource changes, actions, and before/after attributes are evaluated. If a policy denies, the pipeline prevents moving to approval/apply.

### Checks in the Execution Platform

Some Terraform platforms provide integrated policy frameworks such as Sentinel in Terraform Cloud/Enterprise depending on the tier and configuration used. Policies can be attached to workspaces or policy sets and evaluate plans within the workflow. Define enforcement levels and failure handling according to platform configuration.

### Post-Deployment Checks

Cloud policies, configuration recorders, CSPM, or periodic drift scans confirm actual state. When violations are detected, the system generates findings or incidents and routes them to the owning team.

## Policies at the Cloud and Kubernetes Layers

IaC policies are not the only enforcement point. Target platforms can provide guardrails to prevent non-compliant changes even when another pipeline or an operator calls APIs directly.

| Platform | Example Mechanisms | Purpose |
|---|---|---|
| AWS | Service Control Policies (SCPs), IAM policies, AWS Config rules | Restrict actions within an organization/account and detect non-compliant configurations |
| Microsoft Azure | Azure Policy with effects such as deny, audit, or modify depending on policy | Govern resources by subscription, management group, or other scopes |
| Google Cloud | Organization Policy constraints and posture/configuration tools | Set limits at organization/folder/project levels and monitor state |
| Kubernetes | Admission policies, OPA Gatekeeper, Kyverno | Inspect or reject objects on creation/update; some tools also support periodic audits |

Exact names and capabilities depend on the service, version, and configuration. For example, SCPs limit maximum permissions grantable within an account but do not replace IAM permission policies for workloads. Azure Policy has multiple effects and not every policy blocks in the same way. Understand the semantics before designing enforcement.

### Kubernetes Policy Example

An admission policy can require containers not to run as root or to declare resource requests/limits. Gatekeeper and Kyverno allow teams to manage these rules as policies and enforce them when the Kubernetes API receives objects.

The difference from a Terraform plan is that an admission controller sees Kubernetes objects at creation/update time. It can reject a non-compliant Deployment even if the manifest was submitted via kubectl, Helm, a GitOps controller, or another pipeline.

However, admission policies do not inherently control underlying cloud infrastructure such as VPCs, cloud IAM, or storage accounts. Policies must be coordinated across IaC, cloud, and Kubernetes layers.

## Integrating Policy Enforcement into CI/CD

A pipeline can be divided into stages:

```mermaid
flowchart TD
    A[Pull request] --> B[Format and validate]
    B --> C[Static IaC scan and secret scan]
    C --> D[Terraform plan]
    D --> E[Export plan JSON]
    E --> F[OPA/Conftest or policy engine]
    F --> G{Policy pass?}
    G -- No --> H[Block or require exception]
    H --> I[Fix code or request exception approval]
    I --> A
    G -- Yes --> J[Review diff and plan]
    J --> K[Environment approval]
    K --> L[Apply saved plan]
    L --> M[Live compliance and drift monitoring]
    M --> N[Findings, remediation, or audit]
```

Reference sequence:

1. **Pull request:** receive code changes and request metadata.
2. **Static checks:** format, validate, lint, secret scan, and IaC scanner.
3. **Plan:** use the environment's correct backend, providers, and inputs to generate the plan.
4. **Policy evaluation:** evaluate plan JSON against a version-pinned policy bundle.
5. **Review:** responsible reviewers inspect the diff, plan, policy results, and warnings.
6. **Approval:** require dedicated approval for sensitive environments or high-risk changes.
7. **Apply:** apply the reviewed plan if it remains valid.
8. **Post-deployment:** verify compliance on live resources and store audit records.

If the plan changes after review or becomes invalid because state/inputs changed, generate a new plan and re-run policies. Do not apply a new plan without corresponding checks and approvals.

### Fail Closed and Fail Open

When the policy engine cannot run, the pipeline needs predetermined behavior:

- **Fail closed:** disallow deployment when policies cannot be verified. Appropriate for critical security policies or production environments.
- **Fail open:** allow proceeding under defined exception conditions, usually reserved for advisory checks or low-risk systems; failures must be logged and have compensating controls.

Do not accidentally fail open simply because a policy job crashed, timed out, or failed to download the policy bundle. For mandatory policies, evaluation errors must be treated as an inability to verify compliance and block the apply step until resolved.

## Protecting Data During Policy Evaluation

Plan JSON, state, and logs may contain sensitive information such as internal addresses, resource names, network configurations, account IDs, or secrets. Even when Terraform marks an output as `sensitive`, the value can still appear in state or plan files.

When operating a policy engine:

- Restrict read permissions on plan artifacts to necessary jobs and reviewers.
- Do not upload plan JSON to public artifacts or paste full contents into pull requests.
- Include only necessary fields in logs and violation messages.
- Do not write secret values into policy results, exceptions, or fingerprints.
- Protect policy bundles and fixtures if they contain internal architecture details.
- Use separate identities for scanners and policy evaluators; do not grant apply permissions if unnecessary.
- Delete artifacts according to retention periods and organizational audit requirements.

The policy engine should receive controlled data and run in a least-privilege environment. A policy that only reads plan JSON normally needs no permissions to call cloud APIs.

## Handling Policy Violations

When a policy fails, the message should help developers fix the exact issue. A useful result includes policy ID, severity, resource address, violating attribute, reason, and remediation steps.

Handling workflow:

1. Identify the policy ID and affected resource.
2. Read the violated condition and inspect the input data evaluated by the policy.
3. Determine whether this is a misconfiguration, unintended change, or a case needing an exception.
4. If misconfigured, fix the code and generate a new plan.
5. If an exception is needed, provide justification, owner, scope, expiration, and compensating controls for authorized review.
6. Re-run policies on the updated plan after adjustments.
7. Record results, decisions, and evidence for auditing.

Do not modify a policy just to make a specific PR pass without an approved policy requirement change. Policy changes have broad impact and must be reviewed independently as critical code changes.

## End-to-End Example: Blocking Public Storage and Requiring Encryption

Suppose an organization mandates that production storage buckets must not be public and must encrypt data. The workflow could include:

1. Code scanners check bucket configurations and related public access block/encryption resources.
2. Terraform plan shows newly created buckets, attached policies, and whether public access blocks are being deleted.
3. The policy engine evaluates plan attributes to reject public configurations or missing encryption according to the provider schema.
4. Reviewers confirm resources are in the right account/region, policies are not downgraded, and the plan does not delete existing protective configurations.
5. After approval, the pipeline applies the saved plan.
6. The cloud compliance service continues checking the live bucket. If an operator later modifies the policy or disables encryption, a finding is sent to the owner.
7. The owner investigates audit logs, restores the configuration via IaC, and re-runs checks.

In this example, code checks catch issues before planning; plan policies evaluate concrete actions; cloud compliance detects post-deployment changes. Relying on only one check step leaves gaps at other points in time.

## Measuring Policy Enforcement Effectiveness

Policy enforcement should be measured by its ability to reduce risk and support development, not merely by rule count or how many times pipelines are blocked.

Reference metrics:

| Metric | Meaning |
|---|---|
| Policy coverage | Percentage of critical resources, modules, or environments covered by policies |
| Violation rate | Percentage of plans or live resources with violations |
| Block rate | Percentage of changes blocked by mandatory policies |
| False positive rate | Percentage of alerts that do not reflect real violations |
| Exception count and age | Number of active exceptions and how long they remain open |
| Remediation time | Time from violation detection to resolution and verification |
| Repeat violation rate | Rate of violations recurring after remediation |
| Policy test coverage | Percentage of rules with valid, violating, and boundary test cases |

If the block rate is high and mostly false positives, the policy needs refinement or clearer messaging. If exceptions keep growing, the policy may not fit reality or the design process may not account for valid use cases. If coverage is low, add checks at missing layers.

## Common Mistakes

- **Scanning source code only:** misses concrete actions resolved with state/providers and fails to detect post-deployment changes. Add plan and live compliance checks.
- **Checking plans only:** misses drift appearing after apply or resources outside state. Use audit logs and live resource checks.
- **Policies without owners:** rules quickly become outdated or produce false positives. Assign owners and review workflows.
- **Not testing policies:** a small change in Rego or schemas can break violation detection. Use fixtures and positive/negative tests.
- **Using warn for every violation:** alerts lose meaning and fail to stop critical risks. Separate deny/warn/info by impact.
- **Indefinite exceptions:** exceptions become permanent workarounds. Require owners, scope, and expiry.
- **Failing open on policy engine errors:** changes may be applied unevaluated. Choose explicit error behavior based on risk level.
- **Exposing plan JSON:** artifacts can contain sensitive data. Protect access permissions, logs, and retention.
- **Policies checking only one resource form:** the same configuration can be expressed via different resources or modules. Cover real deployment patterns.
- **Modifying policies to bypass one violation:** weakens shared standards. Use controlled exceptions or change policies through dedicated reviews.
- **No post-deployment checks:** resources can be modified manually after a pipeline succeeds. Combine cloud policies, auditing, and drift scans.

## Policy Enforcement Implementation Checklist

Before making policies mandatory in pipelines, confirm:

- Requirements are written as clear conditions with scope and rationale.
- Policy ID, severity, owner, and remediation messages exist.
- Execution layer is defined: code, plan, live resources, or multiple layers.
- Policy bundles and engines are versioned, version-locked, and tested.
- Test cases cover pass, deny, missing data, and relevant resource structures.
- Pipelines use the right commit, variables, providers, modules, and environments.
- Policies are re-run when plans change.
- Deny/warn/info rules and fail-closed/open behavior are explicitly decided.
- Exceptions include owner, reason, scope, approval, compensating controls, and expiration date.
- Plan JSON, state, logs, and policy artifacts are protected.
- Cloud or Kubernetes guardrails exist when out-of-band changes must be blocked.
- Post-deployment compliance checking and drift handling mechanisms exist.
- Metrics exist for coverage, false positives, exception age, and remediation time.

## Conclusion

Checking policies on code, plans, and live resources forms a multi-layered control system for IaC. Code scanning catches errors early; plan policies evaluate concrete actions before apply; platform guardrails and compliance monitoring detect or prevent out-of-pipeline changes.

When policies are managed as code with owners, versions, tests, and time-bound exceptions, teams can enforce consistent rules while accommodating valid needs. Combining automated checks with reviews, least privilege, artifact protection, and post-deployment monitoring helps CI/CD workflows prevent risky changes, trace decisions, and keep infrastructure aligned with organizational requirements.
