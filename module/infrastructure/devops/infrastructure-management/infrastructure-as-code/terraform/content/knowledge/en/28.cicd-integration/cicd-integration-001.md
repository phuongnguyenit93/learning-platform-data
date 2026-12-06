# Designing a Terraform Pipeline from Pull Request to Infrastructure Changes

## 1. Role of CI/CD in Infrastructure Management

Terraform turns HCL configuration into inspectable and executable changes on infrastructure. When multiple people edit configuration together, running plan and apply from personal machines easily leads to missing reviews, using wrong credentials, applying to the wrong environment, or concurrent state writes.

CI/CD brings that process into a controlled flow. Each change goes through automated checks, plan generation, review, approval, and apply. The pipeline also records the commit, actor, environment, result, and deployment status so the team can trace changes.

A good Terraform pipeline must ensure:

- Every HCL change is checked before merging.
- Reviewers see the infrastructure impact before apply.
- Apply uses the exact configuration and approved plan.
- Credentials are granted only to the required jobs and environments.
- The state backend is accessed in a controlled manner with locking.
- Runs targeting the same state are coordinated to avoid conflicts.
- Production changes have approval and audit.
- Partial failures are investigated based on the current state and a new plan, without blind retries.

A pipeline does not replace Terraform state, providers, policies, or review responsibility. It connects these mechanisms into a repeatable deployment workflow.

## 2. Flow from Pull Request to Infrastructure

A common flow consists of the following stages:

1. A developer creates a branch and modifies HCL.
2. A pull request triggers static checks.
3. CI verifies formatting, structure, modules/providers, and policies.
4. The pipeline generates a plan for the right root module and environment.
5. Reviewers inspect the plan and warnings.
6. Authorized approvers grant approval.
7. The apply job downloads the exact plan and executes it.
8. The pipeline stores the result, updates status, and sends notifications.
9. A scheduled job checks for drift or operational conditions.

~~~mermaid
flowchart TD
    A["Developer creates branch"] --> B["Pull request"]
    B --> C["Format / validate / lint / policy"]
    C --> D{"Static checks pass?"}
    D -->|No| E["Report error to PR"]
    D -->|Yes| F["Plan right root module and environment"]
    F --> G["Review plan"]
    G --> H{"Approval"}
    H -->|Reject| I["Request changes or close PR"]
    H -->|Approve| J["Apply job fetches exact plan"]
    J --> K["Verify identity, workspace, and artifact"]
    K --> L["terraform apply"]
    L --> M["Audit, results, and notifications"]
~~~

The diagram shows the general flow. Each CI/CD platform has different ways of representing jobs, approvals, artifacts, and environments. What matters is that control gates remain intact when mapping to a specific tool.

## 3. Distinguishing Pipeline Job Types

Do not lump all Terraform commands into a single job with broad permissions. Splitting jobs by purpose helps limit credentials and clarify responsibilities.

| Job | Purpose | Typically Required Permissions |
|---|---|---|
| Static validation | Format, validate, lint, and static policy checks | No cloud apply permissions needed |
| Plan | Read state, refresh, and compute proposed changes | Provider API read permissions and backend/locking as required |
| Review | Display plan summary and collect approval | Read review contents per permissions |
| Apply | Execute the approved saved plan | Write state and modify resources within scope |
| Drift detection | Periodically generate a plan to detect discrepancies | Read provider APIs and access state |
| Cleanup/test | Clean up test resources or ephemeral environments | Delete permissions strictly within test scope |

Plan does not always require strictly read-only permissions. The backend may need to create a lock record or update metadata when running plan; providers/data sources may also need specific read permissions. Design policies based on actual backend/provider behavior.

## 4. Trust Boundary of Pull Requests

A pull request is the starting point of the workflow, but code in a PR is not inherently trustworthy. A contributor can modify HCL, provider sources, module sources, provisioners, external data sources, or the workflow file itself.

Several components can execute code or call external services during the pipeline:

- Provider plugins are downloaded and executed on the runner.
- Modules can invoke providers, data sources, or contain provisioners.
- External data sources can execute external programs.
- `local-exec` and `remote-exec` can run commands.
- CI scripts can process PR-supplied data.
- Modified workflows can request tokens or access secrets if permissions are granted broadly.

Therefore, jobs running untrusted PR code should not receive production credentials, sensitive state read access, or apply permissions. For PRs from forks, typically only static checks without secrets are run; if a plan with a real provider is needed, there must be a separate trust model and carefully evaluated least-privilege permissions.

Do not grant credentials simply because a PR needs a plan result. You can use mock providers, backend-less validation, or an isolated test environment to verify most logic beforehand.

## 5. Static Checks in Pull Requests

Basic steps typically include:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false -input=false
terraform validate
~~~

- `fmt -check` detects files not following standard formatting.
- `init -backend=false` downloads providers/modules without initializing the remote backend.
- `validate` checks syntax and configuration consistency.

Additional checks may include:

- HCL linting and naming conventions.
- Version constraint checks.
- Provider source and lock file checks.
- Resource security posture analysis.
- Policy checks on encryption, public access, network ingress, and IAM.
- Detecting accidentally committed secrets.
- Checking module sources and pinned dependencies.

Static checks help catch errors early, but do not prove that plan or apply will succeed on the cloud. Nor do they replace reviewing changes that have real impact.

## 6. Provider and Module Dependencies in CI

The pipeline must use the same dependency selection that was reviewed. Root modules should commit `.terraform.lock.hcl` so runners select provider versions consistently.

Before running plan/apply, verify:

- The Terraform CLI version falls within `required_version`.
- Provider source addresses use the correct namespace.
- Provider constraints intersect across root and child modules.
- The lock file is committed and not unintentionally altered.
- Module Registry versions or Git refs are reproducible.
- CI does not arbitrarily run `terraform init -upgrade` in deployment jobs.

Typically, plan and apply use the exact same commit and lock file. If dependencies change after a plan is generated, a new plan must be created and re-reviewed.

Do not load modules from mutable branches like `main` in production if exact reproducibility is required. Use Registry versions or immutable Git refs per repository policy.

## 7. Selecting the Exact Root Module, Backend, and Workspace

A repository can contain multiple root modules: network, database, application, or per environment. Each job must run from the correct root module directory.

Determine:

- Root module path.
- Backend type and backend configuration.
- Workspace or state key.
- Cloud account/project/subscription.
- Region or location.
- Environment.
- Provider aliases, if any.

Do not rely on branch names to guess the target state. The pipeline should have an explicit mapping between root modules and environments.

Example:

~~~text
infra/
  network/
    environments/
      dev/
      prod/
  application/
    environments/
      staging/
      prod/
~~~

If each directory is a separate root module, the plan/apply job must initialize the backend and select the workspace matching the directory being executed. Checking out the right commit while using the wrong workspace can still impact the wrong environment.

## 8. Plan Job and Saved Plan

The plan job computes changes and saves the plan for reviewer inspection:

~~~bash
terraform init -input=false
terraform plan -input=false -out=tfplan
terraform show -no-color tfplan > tfplan-review.txt
~~~

A saved plan allows the apply job to execute the exact plan that was reviewed:

~~~bash
terraform apply -input=false tfplan
~~~

If the apply job runs a new plan, the result may differ from the plan approved by reviewers. When the workflow requires applying the exact plan, the same saved plan must be passed from the plan job to the apply job and its provenance verified.

Plan artifacts can contain sensitive data. Read permissions must be restricted, artifacts encrypted, tied to the run ID/commit/workspace, integrity-checked, and given a retention expiration. Do not commit plans or state to Git.

Storing plan artifacts with access control and TTL must be implemented as a dedicated pipeline policy; it is a critical security gate between review and apply.

## 9. Meaningful Plan Review

A plan review is not just reading the summary line of resource counts. Reviewers need to determine whether the changes match the PR's goal and the environment's risk profile.

Points to check:

- Which resources are created, updated, replaced, or deleted?
- Are there any changes outside the PR scope?
- Are production resources or shared infrastructure affected?
- Did any attributes change due to provider or module defaults?
- Did public network exposure, IAM privileges, or encryption settings change?
- Are sensitive data or stateful resources affected?
- Were any dependencies reordered or replaced?
- Does the plan contain important unknown values that need verification after apply?

Pay special attention to replacement and deletion markers. A small HCL change can cause a resource to be replaced, leading to downtime or data loss if there is no migration plan.

Reviewers must understand both the technical intent and operational impact. Do not approve a plan just because it has no syntax errors.

## 10. Approval and Protected Environments

Approvals should be placed at boundaries with appropriate risk. Dev changes can be auto-applied after checks pass; production typically requires independent reviewers or approvers.

Mechanisms that can be used:

- Protected branches and required status checks.
- CODEOWNERS for sensitive infrastructure directories.
- Environment protection with designated reviewers.
- Change windows for production.
- Approval based on resource type or blast radius.
- Rejection rules when a plan has destroy/replace actions exceeding a threshold.
- Separating the plan creator and the approver when segregation of duties is required.

Approval must be tied to the reviewed commit, run, and plan. If code, inputs, dependencies, or the plan change after approval, re-review is required.

Do not allow someone modifying the workflow to automatically bypass the production approval gate. Permissions to edit the pipeline and permissions to approve production are part of the trust boundary.

## 11. Apply Job Executes Only the Approved Plan

The apply job should:

1. Run from the exact commit SHA.
2. Use the same Terraform CLI and dependency lock file.
3. Initialize the exact backend and workspace.
4. Download the saved plan from the exact run/attempt.
5. Verify the artifact digest and approval record.
6. Verify the environment and identity.
7. Run apply with the plan file.
8. Store the result and audit metadata.

Example:

~~~bash
terraform init -input=false
terraform apply -input=false tfplan
~~~

Do not run `terraform apply -auto-approve` in production without a controlled, independent approval gate. When applying a saved plan, the command already has a specific plan; approval must happen before the job executes.

If the apply job must generate a new plan because the artifact was lost or the plan became stale, go back to the review step. Do not use a new plan while keeping the old approval.

## 12. Short-Lived Credentials and Least Privilege

CI runners should not store long-lived static access keys with broad permissions. Prefer OIDC or workload identity federation so jobs receive short-lived credentials after the cloud verifies the issuer and claims.

The trust policy should restrict:

- Repository or project.
- Branch/ref or tag.
- Workflow or job, if supported by the platform.
- Protected environment.
- Audience.
- Event type.
- Session duration.

Separate permissions by task:

| Identity | Primary Permissions |
|---|---|
| Static validation | No cloud credentials needed |
| Plan | Read provider APIs and state backend/locking as required |
| Apply | Modify resources and write state within the assigned scope |
| Drift detection | Read infrastructure and state, send alerts |
| Test cleanup | Delete test resources by tag or dedicated project |

Provider credentials and backend credentials are two separate authentication flows. One role can be used for both if intentionally designed, but must grant exact permissions for state storage/locking and cloud resources.

## 13. State Locking and Concurrency in Pipelines

Two concurrent applies on the same state can cause race conditions, stale plans, or state overwrites. Backend locking protects state during supported operations, but the pipeline still needs job-level coordination.

Recommended practices:

- Use a concurrency group keyed by backend + state key/workspace.
- Allow only one apply at a time on a given state.
- Allow parallel plans if appropriate, but handle stale plans when state changes.
- Do not disable locking with `-lock=false` to avoid waiting.
- Use an appropriate `-lock-timeout` for wait times.
- Investigate old locks before running force-unlock.
- Avoid having two root modules manage the same remote object.

A concurrency key based only on branch name is usually insufficient. Two different branches can still write to the same production state. Locks should be keyed by state identity, not just branch name.

State locking does not replace approval or artifact validation. It protects state operations, whereas pipeline controls protect who can run and which plan gets applied.

## 14. Independent Environments and Promotion

A change can be deployed through dev, staging, and then production. However, each environment has different state, credentials, variables, and possibly provider contexts.

You can use the same source commit, but a separate plan must be generated for each environment:

1. Merge the reviewed change.
2. Generate a plan for dev.
3. Apply and verify dev.
4. Generate a new plan for staging.
5. Review and apply staging.
6. Generate a production plan against production state.
7. Review/approve production.
8. Apply the saved production plan.

Do not reuse a staging saved plan for production. A saved plan is bound to the state and context at the time of creation, not a portable configuration bundle across environments.

Promotion should keep the same source revision while generating a new plan per state. This lets reviewers see the actual impact in each environment.

## 15. Example GitHub Actions Structure

The following example illustrates basic jobs. Action versions, credential federation, backend, environment, and approval conditions must be adapted to your real system.

~~~yaml
name: Terraform CI

on:
  pull_request:
    paths:
      - "infra/**"
      - ".github/workflows/terraform.yml"
  push:
    branches:
      - main
    paths:
      - "infra/**"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.8.5
      - name: Format check
        working-directory: infra/network
        run: terraform fmt -check -recursive
      - name: Init without backend
        working-directory: infra/network
        run: terraform init -backend=false -input=false
      - name: Validate
        working-directory: infra/network
        run: terraform validate

  plan:
    if: github.event_name == 'push' || github.event_name == 'workflow_dispatch'
    needs: validate
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.8.5
      - name: Configure short-lived cloud identity
        run: echo "Configure OIDC federation for the plan role"
      - name: Plan
        working-directory: infra/network
        run: |
          terraform init -input=false
          terraform plan -input=false -out=tfplan
      - name: Upload saved plan
        uses: actions/upload-artifact@v4
        with:
          name: terraform-plan-${{ github.run_id }}-${{ github.run_attempt }}
          path: infra/network/tfplan
          retention-days: 2

  apply:
    if: github.event_name == 'push' || github.event_name == 'workflow_dispatch'
    needs: plan
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.8.5
      - name: Configure short-lived cloud identity
        run: echo "Configure OIDC federation for the apply role"
      - name: Download plan
        uses: actions/download-artifact@v4
        with:
          name: terraform-plan-${{ github.run_id }}-${{ github.run_attempt }}
          path: infra/network
      - name: Initialize
        working-directory: infra/network
        run: terraform init -input=false
      - name: Apply reviewed plan
        working-directory: infra/network
        run: terraform apply -input=false tfplan
~~~

This is a skeleton illustrating the flow, not a complete production workflow. The identity configuration step must be replaced with actual federation actions or commands; artifacts need digests/provenance and approval tied to the exact content. In a real system, also ensure the apply job runs after approval rather than relying solely on job names or the workflow being triggered from `main`.

Do not use this template as-is for every repository. Add path mapping for root modules, state-based concurrency groups, policy checks, branch protection, action pinning, and error handling.

## 16. Handling Path-Based Changes in a Monorepo

A repository can contain many root modules. If each PR only changes a portion, the pipeline can identify affected root modules to run corresponding checks.

Example:

~~~text
infra/
  network/
  database/
  applications/
    billing/
    catalog/
~~~

Path filters can decide which jobs to run. However, dependencies must be accounted for: changing a shared module can affect multiple root modules even if the root module files themselves did not change.

The workflow should:

- Identify changed files.
- Identify dependent modules.
- Run fmt/validate for all affected root modules.
- Generate plans for each affected state.
- Avoid combining multiple states into a single apply job without clear boundaries.
- Clearly list the root module and workspace in PR results.

Do not skip checks for a root module just because its direct files did not change if a shared dependency changed.

## 17. Drift Detection and Scheduled Pipelines

Drift occurs when actual infrastructure differs from what the Terraform configuration/state describes—for example, someone modifies settings in the cloud console or an external controller changes an attribute.

The pipeline can run a scheduled plan to detect drift:

~~~bash
terraform init -input=false
terraform plan -detailed-exitcode -input=false
~~~

With `-detailed-exitcode`:

- Exit code 0: no changes in the plan.
- Exit code 1: error while generating the plan.
- Exit code 2: changes detected.

The drift job should distinguish exit code 2 from execution errors. Do not auto-apply every detected change: drift could be an emergency change, an autoscaling change, or an out-of-band operation needing investigation.

Typically, the drift job creates an alert or issue for the owner. The team determines which changes should be codified in HCL, which should be reverted, and which controller holds valid ownership.

## 18. Policy-as-Code and Guardrails

Beyond manual review, pipelines can enforce policies on configuration or JSON plans.

Example guardrails:

- Disallow public storage buckets without an exception.
- Require encryption at rest.
- Do not open SSH/RDP to the entire Internet.
- Do not grant wildcard admin permissions to workloads.
- Production databases must have backups and deletion protection.
- Resources must have owner, environment, and cost-center tags.
- Disallow destroying certain critical resources without additional approval.

Policies can run before plan on HCL or after plan on the JSON representation. Checking the plan evaluates the actual changes Terraform intends to make.

Policy failures should return actionable messages: resource address, violating attribute, and remediation guidance. Exceptions need an owner, reason, and expiration to avoid turning policies into rules that can be arbitrarily bypassed.

## 19. Testing in the Pipeline

Terraform tests can supplement PR workflows:

- Plan tests check inputs, resource arguments, and configuration branches.
- Mock provider tests verify logic quickly without calling real cloud APIs via mocked providers.
- Apply integration tests verify real provider behavior in a sandbox.

Do not run apply tests on production. Apply tests can create real resources, incur costs, and require cleanup permissions. Use a dedicated project/account, quota limits, identifying tags, and track leftover resources.

A balanced strategy typically runs fmt/validate/plan/mock tests on PRs, while apply integration tests run on a schedule or before releases in an isolated environment.

## 20. Handling Apply Failures and Partial Deployments

Terraform apply can fail after some resources have already been created or updated. Do not assume a failed apply rolls back all changes.

When an apply job fails:

1. Preserve logs and run metadata.
2. Identify the backend/workspace and state lock.
3. Inspect the current state.
4. Verify actual resources on the provider.
5. Investigate permission, quota, API, dependency, or timeout errors.
6. Generate a new plan from the current state.
7. Review remaining changes.
8. Continue apply only after appropriate approval.

Do not blindly retry an old saved plan. State may have been partially updated and the plan may be stale. Do not use `terraform state rm` or edit state to hide errors before determining ownership and remote identity.

Infrastructure rollback also does not mean simply reverting a Git commit. Reverting HCL may produce a different plan; review the new plan and decide recovery actions explicitly.

## 21. Pipeline Observability and Auditing

A run must provide enough information for the team to answer: who deployed, which commit, which environment, which plan was approved, and what was the outcome?

Record:

- Repository, commit SHA, branch/ref.
- Workflow, job, run ID, and attempt.
- Root module path.
- Terraform CLI version and provider lock file revision.
- Backend/workspace/state key or environment identifier.
- Plan summary and artifact digest.
- Approval identity and timestamp.
- Apply identity/role and session.
- Apply result, duration, and errors.
- Drift info or policy warnings.

Do not put credentials, secrets, raw state, or binary plans into standard logs. Store artifacts and audit metadata under different retentions: binary plans need a short TTL, while deployment metadata may be retained longer per audit requirements.

Post-deploy notifications should clearly state status, environment, commit, and a link to the run record. Avoid sending just "success" without indicating what changes were made.

## 22. Common Anti-Patterns

| Anti-pattern | Risk | Improvement |
|---|---|---|
| Apply directly from every PR | Untrusted code can alter infrastructure | PRs only run checks; apply via protected workflows |
| Fork PR receives production credentials | Can read state or call cloud APIs | Block secrets/OIDC for untrusted code |
| Single job runs both plan and apply with admin rights | Hard to control approval and blast radius | Separate jobs and identities by task |
| Apply generates a new plan after review | Executed changes differ from approved content | Apply the exact saved plan |
| Unpinned CLI/provider/module | Results vary across runners | Lock versions and commit the lock file |
| Naming artifact `latest` | Apply may fetch the wrong plan | Tie artifacts to run ID/attempt |
| No concurrency control per state | Two applies on the same state can conflict | Use a concurrency key based on state identity |
| Using staging plan for production | Wrong backend and state context | Generate a separate plan for each environment |
| Auto-applying drift without triage | Can overwrite emergency changes or controllers | Create alerts and review drift |
| Retrying old plan after apply failure | State may have changed | Inspect state and generate a new plan |
| Long-lived static cloud keys | Credentials easily leaked and hard to revoke | OIDC/workload identity and short-lived sessions |
| Not saving audit metadata | Hard to investigate changes | Link run, commit, approval, and apply result |

## 23. Pipeline Design Checklist

**Pull request and trust**

- Does the PR run format, validate, and lint?
- Is code from forks restricted from sensitive credentials and state?
- Are workflow changes reviewed like infrastructure code?
- Are CODEOWNERS or required reviews set for sensitive directories?

**Plan and review**

- Does the plan run in the right root module, backend, and workspace?
- Are Terraform CLI/provider/module versions controlled?
- Do reviewers see create/update/replace/delete actions and policy warnings?
- Do plan artifacts have access control, integrity, and retention?
- Is approval tied to the exact commit and plan?

**Apply**

- Does the apply job run from the exact commit?
- Does apply use the approved saved plan?
- Does the identity have short-lived credentials and least privilege?
- Does production have protected environments and approval?
- Is concurrency locked by state identity?

**Operations**

- Are stale plans and apply failures handled?
- Is there scheduled drift detection?
- Are audit records and result notifications in place?
- Is there a runbook for state and infrastructure recovery?
- Are there appropriate test sandboxes and cleanup?

## 24. Key Takeaways

A Terraform pipeline connects pull requests, static checks, plan, review, approval, and apply into a repeatable and auditable process. Untrusted PRs should only run steps that do not require secrets or production permissions. Plan jobs need appropriate backend/provider access; apply jobs should execute only the reviewed saved plan on the exact commit, workspace, and environment.

Separate identities by task, use OIDC/workload identity and least privilege, lock concurrency by state, generate separate plans per environment, and run scheduled drift detection. When apply fails, state may have partially changed; verify state and generate a new plan before continuing. A good pipeline does not merely automate Terraform commands—it protects trust boundaries, access rights, approved content, and full traceability of every infrastructure change.
