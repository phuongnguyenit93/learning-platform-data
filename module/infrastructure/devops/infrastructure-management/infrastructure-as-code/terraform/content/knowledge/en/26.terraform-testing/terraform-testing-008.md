# Combining Linting, Configuration Scanning, and Security Checks Appropriately

Terraform provides checking commands such as `terraform fmt` and `terraform validate`, yet they do not cover every issue around HCL quality, provider conventions, or security risks. Infrastructure repositories also need to catch deprecated resource usage, overly permissive configurations, unencrypted storage, committed secrets, and changes violating organizational policies.

A sound pipeline combines multiple layers: a formatter maintains consistent layout; a validator verifies Terraform structure; a linter catches questionable HCL/provider usage; a scanner uncovers misconfigurations; a secret scanner finds sensitive data; and a policy engine evaluates planned changes. These steps catch issues early and produce review evidence before apply.

No single tool proves an entire infrastructure is secure. Each tool examines configurations from a different angle with its own rule coverage and limits. This lesson explains how to select, configure, and combine linting, configuration scanning, and security checking tools in a Terraform workflow while managing false positives, exceptions, and sensitive artifacts.

## 1. Check Layers in a Terraform Workflow

A verification workflow typically consists of multiple layers, each answering a distinct set of questions:

1. **Formatting:** Is HCL formatted according to shared conventions?
2. **Validation:** Is the configuration valid against the Terraform language and loaded provider schemas?
3. **Linting:** Are there questionable resource, argument, provider, or expression usages?
4. **Misconfiguration scanning:** Do any settings violate best practices or security baselines?
5. **Secret scanning:** Have credentials, tokens, or private keys been introduced into source?
6. **Policy checking:** Does the change plan comply with organizational rules?
7. **Plan review:** Are Terraform's planned actions aligned with intent?

~~~mermaid
flowchart TD
    A["Pull request / commit"] --> B["terraform fmt"]
    B --> C["terraform init and validate"]
    C --> D["TFLint"]
    D --> E["Trivy / Checkov"]
    E --> F["Secret scanning"]
    F --> G["terraform plan"]
    G --> H["Policy check on plan"]
    H --> I["Review and approval"]
    I --> J["Pipeline apply"]
~~~

The exact order depends on the repository. Some scanners can run in parallel with validation or linting right after checkout. Plan and policy checks require providers, backends, or credentials as configured, so they need dedicated setup.

### 1.1. Formatting Is Not Linting

`terraform fmt` standardizes HCL presentation: indentation, whitespace, and expression layout. It does not evaluate whether a security group is open to the Internet, a bucket is public, or an IAM policy is overly broad.

~~~bash
terraform fmt -check -recursive
~~~

This command checks formatting and exits non-zero if files need formatting. When running locally to fix files automatically, use `terraform fmt -recursive`.

### 1.2. Validate Is Not a Security Scan

`terraform validate` checks whether configuration is valid against syntax and loaded schemas. It catches invalid arguments, broken references, or incompatible types.

However, a valid configuration can still be insecure. For instance, a security group opening admin ports to the entire Internet may match the provider schema while violating security policy.

### 1.3. Linting and Scanning Complement Each Other

Linters typically focus on code quality, Terraform idioms, and provider usage. Scanners focus on configurations that pose security, compliance, or reliability risks.

One issue may be flagged by multiple tools, though results and severities may differ. Teams should designate a primary tool for each check category to avoid duplicate alerts that complicate triage.

## 2. Selecting Tools by Purpose

Do not install numerous scanners without defining who will handle their output. Choose a minimal toolset matched to repository size, cloud provider, security requirements, and rule maintenance capacity.

| Tool/mechanism | Primary purpose | Example findings |
|---|---|---|
| `terraform fmt` | HCL formatting | Inconsistent indentation or layout |
| `terraform validate` | Terraform configuration check | Invalid arguments, broken references, type mismatches |
| TFLint | Terraform linting and provider rules | Deprecated usage, questionable provider/resource settings |
| Trivy config | IaC misconfiguration scanning | Risky storage/network/identity configurations |
| Checkov | Static analysis and policy checks for IaC | Encryption, public access, IAM, and compliance |
| Gitleaks or equivalent secret scanner | Secret detection in repositories | Committed tokens, keys, credentials |
| OPA/Conftest or policy engine | Custom policy checks on plans/configs | Blocking untagged resources or disallowed regions |

Rule names, severity ratings, and supported checks vary by tool version. Pin scanner versions and consult documentation for the exact version in use.

### 2.1. TFLint for Terraform Code Quality

TFLint is a Terraform linter. It detects Terraform language issues, provider configurations, and extensible ruleset violations.

TFLint helps catch:

- Deprecated arguments or resources.
- Expressions and configurations showing error patterns.
- Organizational naming or convention rules.
- Provider-specific rules via corresponding plugins.
- Issues not caught by `validate` alone.

TFLint does not replace dedicated security scanners. A configuration can pass linting cleanly yet still contain dangerous misconfigurations.

### 2.2. Trivy and Checkov for Misconfiguration Scanning

Trivy can scan IaC configurations for insecure settings. Checkov also analyzes Terraform and other IaC formats against policy checks.

Teams can designate one tool as the primary scanner and add a second only if it provides genuinely needed rules or workflows. Running two scanners with overlapping goals and no deduplication process inflates noise and triage overhead.

### 2.3. Secret Scanning Is a Separate Layer

Secret scanners search for credentials or sensitive values in source code and repository history. Misconfiguration scanners do not reliably detect secrets across all files.

Examples of data to detect:

- Cloud access keys.
- API tokens.
- Private keys.
- Passwords hardcoded in variable defaults.
- Credentials in tfvars files.
- Secrets embedded in shell scripts or pipeline YAML.

When a committed secret is detected, removing the line in a new commit is insufficient. Revoke/rotate the credential and handle Git history according to organizational security procedures.

### 2.4. Policy Engines for Organization-Specific Rules

Public scanners ship general rule sets, while organizations often have custom requirements:

- Production resources must carry owner and cost-center tags.
- Workloads may deploy only into approved regions.
- Storage holding sensitive data must enable encryption.
- Security groups must not expose admin ports to the Internet.
- Critical resources must configure backups/retention.
- Public endpoints require approved exceptions.

OPA/Conftest or an appropriate policy framework can evaluate Terraform plans or configuration data against these rules.

## 3. Standardizing the Checking Environment

Lint and scan results are comparable only when runs use identical source, tool versions, and rule sets.

Before designing a pipeline, determine:

- Supported Terraform CLI version.
- Provider versions and lock file.
- TFLint version.
- Trivy/Checkov/secret scanner versions.
- Required plugins or rule sets.
- Tool download sources and package verification.
- Log and artifact storage methods.
- Tool update policy.

### 3.1. Pinning Tool Versions

Avoid using an unpinned binary that drifts over time. When rule sets change, the same commit can suddenly yield different scan results.

Pin versions via:

- Container images with version tags or digests.
- Tool version managers.
- Version-pinned pipeline actions/plugins.
- Internal artifact repositories.
- Checksum-verified installation scripts.

Log tool versions in CI output so reviewers know which environment produced the results.

### 3.2. Using the Terraform Lock File

`.terraform.lock.hcl` records provider selections and checksums. Commit it according to repository policy so runners use verified providers.

~~~bash
terraform init -backend=false -lockfile=readonly
terraform validate
~~~

This assumes the repository has committed its lock file and runners can fetch providers/modules. If the lock file does not exist or providers need updating, run a dedicated init process and review lock file changes before merging.

### 3.3. Never Let Linting Steps Auto-Update Dependencies

A lint step should inspect source exactly as committed. Avoid letting CI implicitly upgrade providers or modules, as scan results would no longer reflect the dependencies proposed by the pull request.

## 4. Formatting and Terraform Validation

Formatting and validation form the minimum baseline of every Terraform pipeline.

### 4.1. Checking Format

~~~bash
terraform fmt -check -recursive
~~~

If it fails, developers run:

~~~bash
terraform fmt -recursive
~~~

Then review the diff and commit the formatting changes. Do not let CI reformat files in the workspace silently without producing a clear pull request diff.

### 4.2. Initializing Without a Backend

For configuration checks that do not read/write remote state, use:

~~~bash
terraform init -backend=false -lockfile=readonly
~~~

Depending on the configuration, Terraform still needs registry access to fetch providers and modules. If a runner lacks network access or a dependency cache, init can fail even when HCL is valid.

### 4.3. Validate

~~~bash
terraform validate
~~~

Validate checks configuration inside the working directory once dependencies are initialized. In monorepos with multiple root modules, run it inside each root module under test.

Do not run validate only at the repository root if actual Terraform configurations live in subdirectories not called as a single root module.

## 5. Configuring TFLint

TFLint reads configuration from `.tflint.hcl`. You can enable the Terraform ruleset and configure needed plugins.

Basic configuration example:

~~~hcl
config {
  format = "compact"
}

plugin "terraform" {
  enabled = true
  preset  = "recommended"
}
~~~

Presets and rules vary across TFLint versions. Consult documentation for your pinned version and choose rules matching the Terraform CLI version supported by the repository.

### 5.1. Initializing Plugins and Running Lint

~~~bash
tflint --init
tflint
~~~

For repositories containing multiple modules or root modules:

~~~bash
tflint --recursive
~~~

TFLint may need to download plugins during init. In tightly network-controlled CI environments, cache plugins or serve them from internal sources per organizational policy.

### 5.2. Adding Provider-Specific Rulesets

TFLint provides plugin rulesets for several providers. If a project targets AWS, Azure, or Google Cloud, select the matching provider plugin and pin its version.

Example plugin structure to adapt from your plugin's documentation:

~~~hcl
plugin "provider_rules" {
  enabled = true
  source  = "github.com/terraform-linters/tflint-ruleset-provider"
  version = "VERSION_APPROVED_BY_TEAM"
}
~~~

Plugin name, source, and version here are illustrative placeholders. Replace them with actual organization-approved plugins; never commit placeholders into live configuration.

### 5.3. Triaging TFLint Findings

When TFLint reports an issue, evaluate:

- Is this a configuration error likely to fail, or merely a convention?
- Does the rule apply to the current provider version?
- Is a legacy module pending migration?
- Is there a valid reason for an exception?
- Will fixing it alter resource addresses or plans?

Do not disable an entire ruleset just because one rule does not fit. Scope configuration overrides narrowly and document the rationale.

## 6. Scanning Misconfigurations with Trivy

Trivy includes a config scan command for IaC configurations. General command:

~~~bash
trivy config .
~~~

You can set severity thresholds and exit codes for pipelines:

~~~bash
trivy config --severity HIGH,CRITICAL --exit-code 1 .
~~~

This example fails the pipeline when HIGH or CRITICAL findings appear under the active Trivy version and ruleset.

### 6.1. Choosing Scan Scope

For a Terraform repository, verify whether the scanner sees:

- Root modules per environment.
- Internal child modules.
- Shared HCL files.
- Module sources fetched from registries or Git.
- Configuration-generating template files.
- Related JSON/YAML deployment files.

Scanners can behave differently with remote modules or generated files. Check tool documentation to confirm actual coverage rather than assuming one command at the repo root inspects every dependency.

### 6.2. Choosing Severity Thresholds

| Level | Suggested handling |
|---|---|
| CRITICAL | Block merge/deploy; require fix or urgent approved exception |
| HIGH | Usually block merge; require owner and remediation deadline |
| MEDIUM | Track finding per SLA or risk acceptance |
| LOW | Monitor and improve by priority |
| UNKNOWN | Review manually before deciding |

Scanner severity alone does not reflect real environmental impact. A HIGH rule on an unused resource may carry less practical risk than a MEDIUM rule on a public production resource. Combine severity with exposure, data sensitivity, blast radius, and exploitability.

### 6.3. Avoiding Partial Scans

If a repository has multiple root modules, define how scanners traverse all directories. In monorepos, scan each root module or all designated IaC directories.

Do not scan an entire repository blindly if it contains generated outputs, vendored code, or non-deployed fixtures. Review include/exclude settings so production modules are never skipped.

## 7. Scanning Terraform with Checkov

Checkov analyzes Terraform configurations against security and compliance rules.

~~~bash
checkov -d . --framework terraform
~~~

Specify exact root module directories or frameworks per repository layout. Check flags and rule sets against the pinned Checkov version.

### 7.1. Types of Configurations Checked

Depending on provider and rule set, scanners can detect:

- Storage without encryption enabled.
- Buckets or databases permitting public access.
- Security groups opening inappropriate ports.
- IAM policies granting broad permissions.
- Disabled logging or auditing.
- Critical resources missing backups.
- Weak TLS or transport policies.
- Resources missing required tags or attributes.

Do not assume every item in this list is enabled by default. Inspect actual scan results and rule set configurations.

### 7.2. Source Scans vs. Plan Scans

Source scans inspect HCL directly. Plan scans inspect Terraform plan data, revealing resource states and evaluated expressions.

Some scanners can read Terraform plan JSON. Protect plan JSON artifacts carefully because they can contain secrets or sensitive attributes.

Never upload plan JSON to public systems or store it as an unrestricted artifact. Enforce short retention and delete per policy after review.

### 7.3. Choosing a Primary Scanner

If you already use Trivy, Checkov, or an equivalent tool, evaluate rule coverage and workflow fit. Add Checkov alongside Trivy only for a clear need such as custom policies, reporting formats, or supplemental rule coverage.

Running multiple scanners does not increase security proportionally. Measure actionable findings, overlap, and triage time.

## 8. Secret Scanning for Terraform Repositories

Terraform often references secrets, yet secrets must never be hardcoded into HCL, tfvars, or pipeline files.

Secret scanners can run on:

- Current working tree.
- Pull request diffs.
- Scheduled Git history scans.
- Related configuration files and scripts.
- Pipeline-generated artifacts where policy permits.

Example with Gitleaks:

~~~bash
gitleaks dir .
~~~

Syntax and behavior depend on the Gitleaks version. This command scans the working tree; to scan Git history, use the repository mode of your pinned version, such as `gitleaks git .`. Choose diff or history modes per workflow needs. In CI, use a mode that catches new secrets without rescanning full history needlessly on every pull request.

### 8.1. When a Secret Is Detected

Response workflow:

1. Identify the credential type and where it may have been exposed.
2. Revoke or rotate the credential per procedure.
3. Assess access scope and suspicious activity.
4. Remove the secret from current source.
5. Rewrite/scrub Git history if required by policy.
6. Update the secret manager or credential-issuing mechanism.
7. Document the incident and re-scan the repository.

Simply deleting the secret from a file does not invalidate the old credential. Once committed or pushed, assume the secret may be compromised and follow incident response procedures.

### 8.2. Terraform `sensitive` Does Not Equal Secret Security

The `sensitive = true` attribute restricts value display in certain Terraform outputs. It does not encrypt copies of secrets inside state or plans.

Never commit state, plans, or tfvars containing secrets to Git. Protect backends, CI artifacts, logs, and user access.

## 9. Policy as Code on Terraform Plans

Static scanners inspect HCL source, yet some policies must evaluate configurations after Terraform resolves modules, variables, and expressions. In those cases, inspect Terraform plan JSON.

~~~bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
conftest test tfplan.json --policy policy/
~~~

Pin Conftest/OPA versions and write policies matching Terraform's plan JSON schema. Do not run this example without designing policies and protecting the resulting artifacts.

### 9.1. Policies Suitable for Plan Checking

- Production resources must carry an owner tag.
- Resources may be created only in approved regions.
- No public IPs for private workloads.
- Storage requires encryption.
- Security groups must not open admin ports to unapproved ranges.
- Production databases must have backup retention.
- Destructive resource changes require additional approval.

### 9.2. Handling Unknown Values

In plans, certain attributes remain unknown until apply. Policies must distinguish between:

- Known and non-compliant values.
- Known and compliant values.
- Unknown values.
- Attributes absent on the resource type.
- Resources being deleted or replaced.

Do not treat unknown as compliant automatically. For critical policies, require more explicit inputs or block the plan for manual review.

### 9.3. Policy Checks Do Not Replace Plan Review

A policy engine checks only the rules explicitly encoded. It does not grasp all business impacts of a change. Reviewers must still inspect resource diffs, replacements, destroys, dependencies, and blast radius.

## 10. Structuring a CI Pipeline for Linting and Security Scanning

A baseline pipeline can be divided into stages:

| Stage | Tool | Expected outcome |
|---|---|---|
| Format | terraform fmt | Consistent HCL |
| Init/Validate | terraform init, validate | Valid configuration and dependencies |
| Lint | TFLint | No unaccepted lint errors |
| IaC scan | Trivy or Checkov | No findings exceeding blocking threshold |
| Secret scan | Gitleaks or equivalent | No new secrets detected |
| Plan | Terraform plan | Concrete change set |
| Policy | OPA/Conftest or scanner plan mode | Plan satisfies policy |
| Review | Pull request approval | Authorized reviewer sign-off |

### 10.1. Example CI Command Sequence

~~~bash
terraform fmt -check -recursive
terraform init -backend=false -lockfile=readonly
terraform validate
tflint --init
tflint
trivy config --severity HIGH,CRITICAL --exit-code 1 .
gitleaks detect --source . --no-git
~~~

This illustrates a command sequence for a root module with prepared dependencies and tools. Depending on repository layout, run inside each root module or adjust scan scopes. Do not copy verbatim into every pipeline without verifying flags, versions, and access rights.

### 10.2. Separating Credentialed and Non-Credentialed Stages

Formatting, linting, and source scanning typically run without cloud credentials. Init may need registry/module source access; plan against a remote backend or data sources may require cloud credentials.

Scope permissions per stage:

- Source scan jobs need only repository read access.
- Init jobs need only dependency downloads from allowed sources.
- Plan jobs use a read-only role or least-privilege permissions per configuration.
- Apply jobs use a write role gated by appropriate approvals.

Never grant apply permissions to lint or scanner jobs merely because pipeline stages share a runner.

### 10.3. Running Across Multiple Root Modules

In a monorepo:

~~~text
terraform/
├── environments/
│   ├── dev/
│   ├── staging/
│   └── production/
└── modules/
    ├── network/
    ├── compute/
    └── database/
~~~

Ensure scanners run on shared modules and every root module. Scanning only `environments/dev` may miss production modules or shared modules.

Use a pipeline matrix by root module or a controlled discovery step to run tools across all in-scope Terraform directories.

## 11. Managing Findings, False Positives, and Exceptions

Scanners generate findings with varying confidence and context. A sound process handles verification and resolution consistently.

### 11.1. Verifying Findings

For each finding, record:

- Scanner and rule ID.
- File, line, or resource address.
- Severity and description.
- Impact if exploited.
- Whether the resource is actually deployed.
- Environment and exposure.
- Remediation owner.
- Decision to fix, accept, or suppress.

Never dismiss a finding simply by claiming the scanner is wrong. Record evidence explaining why the rule does not apply or how the risk is mitigated.

### 11.2. Distinguishing False Positives from Risk Acceptance

- **False positive:** the scanner misinterpreted the configuration or the rule does not apply to reality.
- **Risk acceptance:** the finding is real, yet the owner accepts the risk temporarily with compensating controls.
- **Exception:** policy allows a conditional waiver with an approver.
- **Fix:** modify the configuration to eliminate the cause.

Never label a genuine risk as a false positive merely because fixing it is hard or time-consuming.

### 11.3. Exceptions Must Have Expiration Dates

An exception should record:

- Specific rule ID and resource/module.
- Technical justification.
- Owner and approver.
- Compensating controls.
- Expiration or review date.
- Tracking ticket.
- Minimum applicable scope.

Avoid suppressing a rule globally or repository-wide when only a single resource needs a waiver.

### 11.4. Preventing Permanent Exceptions

Generate reports for expiring exceptions. Once conditions change, remove the suppression and re-scan. For production resources, review waivers periodically per security policy.

## 12. Prioritizing Findings

Not every finding demands immediate remediation at once. Combine severity, exposure, and impact:

1. Exposed secrets or high-privilege credentials.
2. Public exposure leading to sensitive data or critical control planes.
3. Overly broad IAM permissions or unsafe trust relationships.
4. Unencrypted storage/databases or missing critical backups.
5. Overly permissive network policies.
6. Missing logging/auditing on sensitive resources.
7. Naming, tagging, or convention issues.
8. Code quality and maintainability improvements.

This order is a reference guide. Internal policy and real blast radius may alter priorities.

### 12.1. Assessing Blast Radius

A finding in a shared module can affect dozens of root modules. A bug in a sandbox-only module has a smaller blast radius. Prioritize based on usage breadth, environment count, and exploitability.

### 12.2. Routing by Owner

Every finding needs a clear owner. Platform teams may own shared modules, security teams manage baselines, and application teams handle workload inputs and configurations.

Do not dump all findings onto the security team. Resource owners are usually best positioned to fix configurations properly and assess side effects.

## 13. Protecting Artifacts and Scan Data

Terraform plans, state, and scanner reports can contain sensitive information. Pipelines must protect them as operational data.

### 13.1. Plans and Plan JSON

Binary and JSON plans can hold sensitive values, including values Terraform masks in terminal output. When exporting JSON:

~~~bash
terraform show -json tfplan > tfplan.json
~~~

Ensure you:

- Store them in artifact storage with restricted ACLs.
- Never publish them to public logs or pull request comments.
- Set short retention periods.
- Never send them to unapproved external scanning services.
- Delete them after retention expires per policy.
- Control download permissions.

### 13.2. Scanner Logs

Logs may reveal internal paths, resource names, account IDs, or configuration snippets. Restrict read access and avoid enabling debug output unnecessarily.

### 13.3. State and Lock Files

Never commit state to the repository. Provider lock files are not state and are typically committed to pin dependency selections. Distinguish both in `.gitignore` and code review.

## 14. Integrating Policies and Scanners into Pull Requests

Scanner feedback should appear where reviewers can act without exposing secrets or full sensitive plans.

A useful pull request summary includes:

- Status per stage.
- Terraform and tool versions.
- Finding counts by severity.
- Rule IDs and source paths.
- New findings relative to baseline.
- Active exceptions.
- Links to access-controlled secure artifacts.
- Owners and remediation status.

### 14.1. Blocking Only New Findings vs. All Findings?

Two strategies exist:

- **Baseline mode:** block any newly introduced findings; suited for legacy repositories with large backlogs.
- **Strict mode:** block all findings at selected severities; suited for new repositories or clean baselines.

If using baseline mode, maintain a backlog reduction plan; otherwise old findings can linger indefinitely.

### 14.2. Avoid Making Every Stage Soft-Fail

Some tools offer soft-fail modes that keep pipelines green. This helps during initial rollout or baseline gathering, but critical blocking rules should not remain soft-fail indefinitely.

Distinguish observation stages from enforcement stages. When enabling enforcement, clearly communicate thresholds, exception processes, and effective dates to developers.

## 15. Limitations to Understand When Using Scanners

### Scanners Only See the Data They Receive

If remote modules are not downloaded or files sit outside scan scope, results will miss them. Verify commands, working directories, and exclusion rules.

### Rule Sets Do Not Cover Every Risk

No scanner understands your full architecture, data flows, threat model, or internal policies. Supplement them with custom policies and human review.

### Source Scanning Differs from Runtime Scanning

Source scanning inspects desired configuration. It does not check whether live running resources have drifted. Checking runtime requires cloud security posture management, inventory, or audit tools.

### Validate Does Not Prove Deployability

Valid provider schemas do not guarantee cloud APIs accept requests, quotas suffice, or IAM grants permission. Plans and test environments provide additional evidence.

### Not Every Finding Is an Exploitable Vulnerability

A misconfiguration may indicate risk, yet exposure, data sensitivity, and access controls must be evaluated before concluding actual impact.

### Scanners Do Not Replace Approval

A green pipeline does not mean a change is approved. Production apply still requires review workflows and authorized sign-off.

## 16. Phased Rollout for Verification Checks

For new repositories or teams adding security scanning, roll out in phases:

### Phase 1 — Baseline

- Pick a representative root module.
- Enable fmt and validate.
- Enable TFLint with an appropriate preset.
- Run one IaC scanner.
- Run a secret scanner.
- Collect and triage findings.

### Phase 2 — Standardization

- Pin tool versions.
- Standardize rule configurations.
- Agree on severity thresholds.
- Define an exception process.
- Assign owners and SLAs.
- Protect artifacts and logs.

### Phase 3 — Pull Request Enforcement

- Block format/validation errors.
- Block agreed lint errors.
- Block severe security findings.
- Block newly introduced secrets.
- Add plan policy checks where needed.
- Require approvals for exceptions.

### Phase 4 — Repository-Wide Expansion

- Add remaining root modules.
- Cover shared modules.
- Add provider-specific rules.
- Monitor pipeline duration.
- Remove duplicate rules.
- Periodically update tool versions and rule sets.

### Phase 5 — Continuous Improvement

- Review findings and expiring exceptions.
- Audit scan coverage.
- Track false positive rates.
- Test toolchain upgrades on experimental branches.
- Update policies as architecture evolves.
- Audit logs and artifact access permissions.

## 17. Example Integrated Pipeline

This is a conceptual pipeline example, independent of a specific CI platform:

~~~yaml
stages:
  - quality
  - security
  - plan
  - review

terraform_quality:
  stage: quality
  script:
    - terraform fmt -check -recursive
    - terraform init -backend=false -lockfile=readonly
    - terraform validate
    - tflint --init
    - tflint

terraform_security:
  stage: security
  script:
    - trivy config --severity HIGH,CRITICAL --exit-code 1 .
    - gitleaks detect --source . --no-git

terraform_plan:
  stage: plan
  script:
    - terraform init -lockfile=readonly
    - terraform plan -out=tfplan
    - terraform show -json tfplan > tfplan.json
    - conftest test tfplan.json --policy policy/
  artifacts:
    paths:
      - tfplan
      - tfplan.json
    expire_in: 1 day
    access: restricted
~~~

Fields in this YAML illustrate concepts; artifact syntax, access controls, and job definitions depend on your CI platform. Do not copy this template verbatim if your platform does not support these attributes.

In real pipelines, you should:

- Pin versions of Terraform, TFLint, Trivy, Gitleaks, and Conftest.
- Run inside the appropriate root module.
- Grant least-privilege credentials for plan.
- Protect plan artifacts and JSON.
- Require approval before production apply.
- Store results and commit SHAs for traceability.

## 18. Lint and Security Scanning Review Checklist

Before merging pipeline or scanner configuration changes, verify:

- [ ] Distinct purposes are defined for formatter, validator, linter, and scanners.
- [ ] Terraform CLI and provider lock files are managed.
- [ ] TFLint and plugin versions are pinned.
- [ ] Trivy/Checkov is selected based on needed coverage.
- [ ] Secret scanner covers the right repository scope.
- [ ] Root modules and shared modules are all checked.
- [ ] Exclusions do not skip production configurations.
- [ ] Severity thresholds and blocking rules are published.
- [ ] False positives and exceptions have owners, justifications, and review deadlines.
- [ ] Exposed secrets have a revoke/rotate response procedure.
- [ ] Plan JSON, state, and logs are protected.
- [ ] Policies handle unknown values intentionally.
- [ ] Pipelines do not grant apply rights to lint/scan jobs.
- [ ] Plans are reviewed before apply.
- [ ] Tools and rule sets are updated on schedule.

## 19. Takeaways

Combining linting, configuration scanning, and security checks catches Terraform issues across multiple layers. Use `terraform fmt` for formatting, `terraform validate` for configuration validity, TFLint for linting, Trivy or Checkov for misconfigurations, secret scanners for credentials, and OPA/Conftest or a policy engine for organizational rules.

Choose tools by objective, pin versions, define scan scope, and assign owners to findings. Evaluate severity in the context of exposure and blast radius; false positives, risk acceptances, and exceptions must have evidence, approvers, and expiration dates.

Source scans, plan scans, and runtime audits offer complementary views. Protect state, plan JSON, logs, and artifacts; never grant apply permissions to lint/scan jobs. A green pipeline serves as review evidence, while the apply decision still requires reading and approving the plan per environment procedure.
