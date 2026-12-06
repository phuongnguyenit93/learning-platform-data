# IaC Verification Lifecycle for Proposed Changes in Git

When infrastructure is managed with Infrastructure as Code (IaC), a change typically starts with a commit in Git. A pull request (PR) is the point where the team reviews code, checks configuration, and assesses impact before promoting changes into shared environments. Integrating IaC with CI/CD automates this lifecycle: checking code, running tests, generating a change plan, evaluating policies, requiring approvals, applying the exact plan, and verifying the outcome.

In the **DEVOPS_IAC_FUNDAMENTALS** module, IaC describes the desired infrastructure state and manages dependencies, state, and configuration drift to reproduce environments consistently. CI/CD provides a repeatable and traceable process for changing that state. A well-designed pipeline catches errors early, limits execution permissions, avoids conflicting applies, and records evidence so you know exactly which code produced which change.

## How do Git and CI/CD work together?

Git stores source code history, branches, and proposed changes. CI (Continuous Integration) automatically validates changes on commits or PRs. CD (Continuous Delivery/Deployment) orchestrates the release of reviewed and approved changes to target environments.

For IaC, the workflow typically has two critical stages:

- **On pull requests:** validate configuration, run tests, generate a Terraform plan, and provide evidence so reviewers understand the proposed changes. This stage is generally not permitted to apply to production.
- **After changes are merged or approved:** generate the final plan for the target environment, complete the required approvals, apply the exact approved plan, and verify the infrastructure post-deployment.

A PR establishes a traceable review boundary: who proposed the change, which changes were included, which checks ran, and who approved them. CI/CD turns verification steps into a consistent workflow rather than relying on individual engineers remembering to run commands manually.

## Lifecycle from commit to post-apply verification

A reference lifecycle:

```mermaid
flowchart TD
    A[Commit IaC changes to branch] --> B[Open pull request]
    B --> C[Format, validate, lint, and scan]
    C --> D[Unit/module tests]
    D --> E[Initialize Terraform and generate plan]
    E --> F[Policy checks and impact analysis]
    F --> G[Post summary and evidence to PR]
    G --> H{Checks and review passed?}
    H -- No --> I[Fix code or add evidence]
    I --> C
    H -- Yes --> J[Merge into protected branch]
    J --> K[Generate final plan for target environment]
    K --> L[Approval by environment/risk]
    L --> M[Apply exact saved plan]
    M --> N[Integration, smoke, and health checks]
    N --> O[Monitor drift and store evidence]
```

These steps can be split across multiple workflows or pipelines. For example, a PR pipeline runs checks and generates a plan; a release pipeline runs the production plan, approvals, and apply; a scheduled workflow checks for drift. Regardless of how they are organized, each step must clearly define its inputs, outputs, execution identity, and conditions for advancing to the next step.

## 1. Triggering the pipeline at the right time

A pipeline can be triggered when:

- A new commit is pushed to a branch with an open PR.
- A PR is opened, synchronized, or re-requested for review.
- Changes are merged into a protected branch such as `main`.
- There is a release request or deployment approval for an environment.
- A scheduled drift detection or compliance check runs.

In large repositories, path filters can be used to run workflows only when IaC-related files change, such as `*.tf`, `*.tfvars`, `.terraform.lock.hcl`, modules, policies, or deployment scripts. However, overly narrow filters can miss changes with indirect impact. A change to a shared module can affect multiple environment directories; changes to scripts or policies can also alter pipeline behavior even when Terraform files remain unchanged.

In a monorepo, map the relationship between modules and consumers to select the appropriate test scope. If impact cannot be computed accurately, running broader checks is usually safer than missing an affected consumer.

## 2. Source checks and code quality

Fast checks to run before generating a plan:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

What they do:

- `terraform fmt -check -recursive` checks HCL formatting without modifying files.
- `terraform init -backend=false` downloads required providers and modules without initializing the remote state backend.
- `terraform validate` checks syntax and internal configuration consistency.

Additional checks to consider:

- TFLint to enforce Terraform and provider rules.
- Checkov, Trivy, or an equivalent scanner to detect risky security configurations.
- Provider version and dependency checks via `.terraform.lock.hcl`.
- Unit/module tests to verify inputs, outputs, validations, and configuration logic.
- Secret scanning to catch accidentally committed credentials.

Do not treat a passing `validate` as proof that the infrastructure can be deployed. It does not verify cloud permissions, quotas, API state, network connectivity, or application behavior. Those require a plan, integration tests, and post-apply verification.

## 3. Initializing the right environment and state

When generating a plan for a real environment, the pipeline must explicitly know the backend, workspace, account/project, region, and input variable set. Never let a runner pick a default environment automatically or rely on leftover data from a previous run.

Example high-level steps:

```bash
terraform init -input=false -lockfile=readonly
terraform workspace select production
terraform plan -input=false -out=tfplan
terraform show -no-color tfplan
```

Workspace naming and backend selection must match the repository architecture. Some organizations use separate directories and backend keys per environment instead of Terraform workspaces; in that case, the pipeline must select the right working directory and corresponding backend configuration.

When accessing remote state, a plan may need to read state and lock it during the operation. Therefore, the identity running the plan may require permissions to read state, perform lock/unlock operations according to the backend, and read resource attributes via providers. Grant the exact permissions required for the specific backend; do not assume every plan only needs pure read permissions.

Do not share a single state across environments that require independent permission boundaries and lifecycles. State must be stored in an appropriate backend with access controls, encryption, and locking when supported by the backend. The pipeline must identify exactly which state is being operated on before running plan or apply.

## 4. Generating a plan and presenting changes in the pull request

A Terraform plan shows the intended actions based on configuration, state, and provider-read data. The pipeline should save the plan for review:

```bash
terraform plan -input=false -out=tfplan
terraform show -no-color tfplan
terraform show -json tfplan > tfplan.json
```

Reviewers need to see:

- Which resources will be created, updated, replaced, or destroyed.
- Which attributes are changing and whether the change forces replacement.
- Whether sensitive data resources, shared networking, or IAM are affected.
- Whether any values are only known after apply.
- Whether the plan matches the intended environment, state, commit, provider version, and inputs.
- Whether external dependencies outside state or via scripts need separate inspection.

The pipeline can post a summary to the PR, such as the count of resources to create/update/destroy and a link to the report. Avoid posting the full plan or JSON plan in PR comments if they may contain sensitive values. Artifacts can be stored in a private store with access control and a retention period, linked from the PR.

### Understanding `terraform plan` exit codes

When using `-detailed-exitcode`, Terraform follows this convention:

| Exit code | Meaning |
| ---: | --- |
| `0` | Plan succeeded with no changes to apply |
| `1` | An error occurred while generating the plan |
| `2` | Plan succeeded with proposed changes |

The pipeline must treat exit code `2` as a valid plan with changes requiring review, not confuse it with an error. If `-detailed-exitcode` is not used, rely on command output and the plan artifact to distinguish a no-op from a plan with changes.

## 5. Policy gates and security checks

Once a plan is available, the pipeline can run Policy as Code to enforce guardrails:

- Allow deployments only in approved regions.
- Block non-compliant public databases or storage.
- Require encryption on storage resources.
- Block administrative ingress from `0.0.0.0/0` or `::/0`.
- Require owner, environment, and cost center tags.
- Block destroy operations on data resources without appropriate approval.
- Detect IAM policies granting overly broad permissions.

Example:

```bash
conftest test tfplan.json --policy policy/
```

A policy report should specify the resource address, violated rule, severity, and remediation guidance. The pipeline must distinguish between deny, warning, audit, and waiver. Do not turn every finding into a warning just to let a PR merge; exceptions must have a defined scope, owner, justification, and expiration date.

Policies must run against the exact plan being reviewed. If code, state, or inputs change and the plan is regenerated, policies must be re-evaluated against the new plan.

## 6. Review, branch protection, and approval

CI provides evidence, but accountable reviewers still need to evaluate high-impact changes. Repositories can use branch protection or rulesets to require:

- Required status checks to pass.
- Approval from at least one or more appropriate reviewers.
- CODEOWNERS review for sensitive modules, policies, or directories.
- No direct pushes to the main branch.
- Resolution of all review discussions or requested changes.
- Keeping the PR up to date and re-running checks if the target branch changes.

For production, deployment approval should be tied to a specific environment or saved plan. Reviewers need to know which change, which state, and which artifact they are approving. Merging a PR is not necessarily the final approval to modify production.

## 7. Applying the exact approved plan

A core principle is applying the exact saved plan that was reviewed. If a pipeline generates a plan and later runs `terraform apply` without a plan file, Terraform may compute a new plan based on the current state or inputs. When that happens, the reviewed artifact is no longer what gets executed.

Operational pattern:

```bash
terraform plan -input=false -out=tfplan
terraform show -no-color tfplan
# Policy, review, and approval happen before the next step
terraform apply -input=false tfplan
```

In CI/CD, the plan file is stored as a protected artifact and passed to the apply job through a controlled mechanism. The apply job must verify that the artifact belongs to the exact commit, environment, Terraform version, and provider configuration used when generating the plan.

A saved plan can become stale if state changes after the plan was created. Terraform may reject applying an outdated plan. When that happens, generate a new plan, re-run policies, and re-review; do not silently generate a different plan and apply it under the old plan's approval.

Some organizations generate a plan on the PR so reviewers understand the changes, then after merge generate a final plan on the protected branch and require approval for that final plan before applying. This ensures the plan is computed against the latest state and approval is bound to the exact artifact that will execute.

## 8. Managing identities and secrets in the pipeline

A pipeline may need permissions to read state, query cloud APIs, and apply changes. Do not store long-lived access keys or cloud passwords directly in the repository.

Prefer:

- OIDC or workload identity so runners obtain short-lived credentials.
- Separate roles for plan and apply with appropriate least-privilege permissions.
- Separating read/evaluation permissions from resource modification permissions when architecture permits.
- Scoping roles by repository, branch, workflow, environment, and audience.
- Using a secret manager for necessary sensitive data.
- Masking sensitive values in logs and outputs; never posting secrets in plan comments.
- Never granting production credentials to workflows running code from untrusted pull requests.

Be especially cautious with PRs from forks or external sources. Do not grant secrets or sensitive cloud permissions to workflows executing externally controlled code. Do not use privileged event triggers to check out and execute untrusted PR code. You can run credential-free checks at this stage, then generate the plan with appropriate permissions once the change reaches a trusted branch or condition.

## 9. Concurrency control and state locking

Two pipelines applying to the same state concurrently can cause conflicts. Backend locking helps protect state during supported operations, but the pipeline still needs orchestration to prevent multiple competing changes at the same time.

Recommended practices:

- Use concurrency groups scoped by state or environment, not just by generic workflow name.
- Limit concurrent applies on the same state to one.
- Allow independent environments or states to run in parallel when there are no shared dependencies.
- Do not automatically cancel an in-progress apply just because a new commit arrives, unless a proven safe cancellation procedure exists.
- Handle lock timeouts and stale locks according to a runbook; never delete locks arbitrarily.
- Coordinate ordering across pipelines when one state provides outputs to another state.

Canceling a CI process does not mean cloud API operations have been rolled back. If a runner is stopped mid-apply, inspect state and actual cloud resources before running again. Do not assume retrying the entire pipeline is safe when the previous run's outcome is unclear.

## 10. Reference GitHub Actions workflow example

The snippet below illustrates how to split check and plan jobs for a pull request. This is a reference skeleton; adapt action versions, Terraform installation, backend, provider credentials, and directory names to your repository.

```yaml
name: IaC Pull Request Checks

on:
  pull_request:
    paths:
      - "infrastructure/**"
      - "modules/**"
      - "policy/**"
      - ".github/workflows/iac.yml"

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: infrastructure
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"
      - name: Format check
        run: terraform fmt -check -recursive
      - name: Initialize without backend
        run: terraform init -backend=false -input=false -lockfile=readonly
      - name: Validate
        run: terraform validate

  plan:
    needs: validate
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"
      - name: Configure trusted plan identity
        run: echo "Configure short-lived cloud identity and backend access here"
      - name: Create plan
        working-directory: infrastructure
        run: |
          terraform init -input=false -lockfile=readonly
          terraform plan -input=false -out=tfplan
          terraform show -no-color tfplan > plan.txt
          terraform show -json tfplan > tfplan.json
      - name: Evaluate policies
        working-directory: infrastructure
        run: conftest test tfplan.json --policy ../policy
```

This skeleton is not yet a complete production workflow: the identity configuration step is a placeholder; the plan job must be granted appropriate state/provider permissions and must not use production credentials for untrusted PRs. If storing plan artifacts, add secure upload/download steps with a retention period and restricted access. Do not publish `tfplan.json` publicly because its contents may include sensitive data.

In a real workflow, add a separate apply job that only runs after merge/approval, verifies the artifact and environment, applies the exact saved plan, and then runs integration/smoke tests. Production credentials should be granted through protected environments or OIDC mechanisms restricted to trusted workflows and branches.

## 11. Post-apply verification and failure handling

A successful apply only indicates that Terraform completed the operations reported by the provider. The pipeline should verify further:

- Resource IDs and key attributes via API or provider.
- DNS, routes, firewalls, and connectivity along the right network path.
- IAM/identity via positive and negative access tests.
- Health endpoints, smoke tests, and core business flows.
- Logs, metrics, error rates, and latency over an appropriate observation window.
- Cleanup of temporary resources if the pipeline created a test environment.

If post-deployment verification fails, determine whether the issue lies in provisioning, readiness, configuration, permissions, or the application. Follow a runbook to roll back or recover. Do not automatically destroy all newly created resources if doing so could cause data loss or make recovery harder.

Each run should record the run ID, commit SHA, environment, workspace/state identity, Terraform/provider versions, plan artifact, policy results, approvals, apply result, and test reports. Artifacts may contain sensitive information and must be protected and retained according to policy.

## 12. Post-release drift detection

Infrastructure can be modified outside Git through console actions, other scripts, or another controller. To detect drift, run scheduled plans or use compliance/configuration monitoring services.

A drift workflow typically:

1. Selects the right state and environment.
2. Initializes providers and authenticates with an identity having only the necessary permissions.
3. Runs plan/refresh according to policy.
4. Classifies drift by severity and affected resources.
5. Sends alerts or creates tickets for owners.
6. Codifies valid out-of-band changes into IaC, or plans remediation to restore the desired state.

Do not automatically apply over every drift without understanding its origin. A manual change might be an active incident response measure; overwriting it automatically can make matters worse. Require owner confirmation and coordination before remediation.

## 13. Common mistakes when integrating IaC with CI/CD

- **Applying directly from pull requests:** unreviewed code can alter live environments.
- **Running only validate:** the pipeline misses destroy actions, policy violations, or integration errors.
- **Applying a different plan than the one reviewed:** approval loses its link to the executed artifact.
- **Using production credentials for forked PRs:** untrusted code can exfiltrate or abuse permissions.
- **Allowing concurrent applies on the same state:** easily causes race conditions and state conflicts.
- **Canceling an apply when a new commit arrives:** the runner may stop while cloud operations keep running.
- **Ignoring stale plans:** newer state can invalidate an older plan.
- **Exposing plans/state in public logs or artifacts:** risks leaking sensitive data.
- **Path filters missing dependent modules:** shared module changes without testing consumers.
- **Skipping post-apply checks:** infrastructure is provisioned, yet the service may not be ready.
- **Auto-remediating drift without an owner:** can overwrite incident response changes or approved exceptions.

## Self-check exercise

A PR modifies a shared networking module and updates production configuration. Design a CI/CD lifecycle that satisfies these requirements:

1. Every PR must run format, validate, lint, module tests, and security scans.
2. A Terraform plan must be generated against the correct state and display create/update/replace/destroy actions.
3. Policies must block public databases and administrative ingress from the Internet.
4. Reviewers must approve the exact final plan that will be applied.
5. Production apply must use a short-lived, least-privilege identity and never run from untrusted PRs.
6. No two concurrent applies run on the same state.
7. Connectivity, health, and drift must be checked after apply.

Specify which event triggers each step, its inputs/outputs, who has execution permissions, and which artifacts must be retained. In particular, explain how to handle state changing after plan review or a runner being canceled mid-apply.

Hint: run credential-free checks on the PR; generate the plan with scoped backend/provider permissions and store protected artifacts; run policies against that exact plan; use branch protection and approvals for protected branches/environments; generate a final plan after merge if needed; apply the exact saved plan using OIDC/workload identity; serialize concurrency per state; then run integration/smoke tests and store reports. If a plan becomes stale, regenerate and re-review; if an apply is interrupted, inspect state and live resources before retrying.

CI/CD integration turns IaC changes into an auditable, traceable lifecycle from Git to running infrastructure. When pipelines target the right environment, run appropriate checks, evaluate plans and policies, use least-privilege identities, apply exact approved plans, and verify post-deployment state, teams can change infrastructure safely and consistently.
