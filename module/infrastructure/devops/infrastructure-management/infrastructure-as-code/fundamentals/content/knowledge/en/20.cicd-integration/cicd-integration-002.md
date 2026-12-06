# Separating Preview Stages from Infrastructure-Changing Stages

In CI/CD for Infrastructure as Code (IaC), a single pipeline can validate configurations, plan changes, and execute changes against the cloud. If every step shares an administrative identity and runs automatically on every push, a misconfiguration or unreviewed change can directly impact production.

A safe workflow separates the **preview stage (plan/preview)** from the **modification stage (apply/deploy)**. The preview stage validates code, reads required state, generates a plan, and provides evidence for review. The apply stage runs only with approved code and plans, using an identity granted write permissions within its assigned scope.

This separation helps reviewers understand changes before execution, restricts pull request permissions, protects state and secrets, and ensures the pipeline applies the exact approved plan.

## 1. Two stages with distinct purposes

**Plan/preview** answers: if the current configuration is applied, what does the tool intend to do?

**Apply/deploy** answers: who is authorized to execute those changes, in which environment, and under what approval?

| Stage | Objective | Typical permissions needed | Output |
|---|---|---|---|
| Code checks | Verify syntax, formatting, and baseline rules | Repository read | Format, validate, and static scan results |
| Plan/preview | Compute intended actions and detect drift | Read state, query required APIs, appropriate backend permissions | Plan, policy results, review report |
| Review/approval | Assess impact and authorize changes | Review or approval permissions | Recorded decision |
| Apply/deploy | Execute exact approved changes | Infrastructure write and state update permissions | Apply output, updated state |
| Post-deploy verification | Verify resources and services after deployment | Appropriate read/test permissions | Health checks, tests, and deployment evidence |

Not every plan is completely free of side effects. Terraform can call APIs, query data sources, execute provider plugins, and run external data sources. An external program invoked by configuration can perform external actions. Therefore, plans should run on trusted code, isolated runners, and least-privilege cloud permissions; inspect which providers and data sources are used.

## 2. Why should you not auto-apply every change?

If every push uses credentials with write access to production, risks arise from:

- An unreviewed pull request creating, modifying, or deleting resources.
- An experimental branch pointing to the wrong workspace, account, or region.
- A change replacing a database, volume, or network without the reviewer noticing.
- Exposed pipeline credentials allowing unauthorized parties to alter infrastructure.
- Two pipelines applying to the same state concurrently, causing conflicts or unintended changes.
- A job running from a fork or untrusted source attempting to exfiltrate secrets or tokens.
- An outdated plan no longer reflecting state at apply time.

Separating permissions and stages lowers the probability that an unapproved change touches live resources. It also establishes clear control gates for production, where destructive or data-impacting operations require closer review.

## 3. Common flow: plan on pull request, apply after merge

A common workflow uses two types of plans.

A **speculative plan** is generated on a pull request so reviewers can see the expected impact. This plan supports early feedback, but is typically not the artifact used to apply to production.

After the pull request is merged into a protected branch, the pipeline generates a **deployment plan** from the approved commit. That plan is checked against policies, stored as a secured artifact, and routed through an approval step. Once approved, the apply job executes that exact artifact.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Format, validate, static scan"]
    B --> C["Speculative plan"]
    C --> D["Review changes on PR"]
    D --> E{"Merged?"}
    E -->|No| F["Update code or close PR"]
    E -->|Yes| G["Deployment plan on merged commit"]
    G --> H["Policy checks and save plan artifact"]
    H --> I["Review deployment plan"]
    I --> J{"Approved?"}
    J -->|No| K["Stop or create a new change"]
    J -->|Yes| L["Apply exact saved plan"]
    L --> M["Post-deploy verification"]
~~~

Key point: the plan on the pull request and the deployment plan after merge may differ. The main branch may have received other commits, state may have changed, or deployment inputs may differ. If exact approval of the actions to be executed is required, reviewers must inspect the deployment plan corresponding to the deployment commit and environment.

## 4. Plan needs read access; apply needs write access

Different identities should be used for different stages.

### Plan job identity

A plan job typically needs to:

- Read the repository and modules.
- Read state from the backend.
- Use the locking mechanism appropriate for the backend.
- Query cloud APIs to refresh resources or read data sources.
- Read only the configuration and secrets genuinely needed for planning.

A plan job should not have permissions to create, modify, or destroy infrastructure. However, reading backend state and managing locks may require limited write permissions to the lock object depending on the backend. This is distinct from write permissions for cloud resources.

Some providers/APIs have permission models that do not cleanly separate read and write. Verify least-privilege permissions for each provider, data source, and backend rather than granting a broad administrative role.

### Apply job identity

An apply job receives write permissions only after the pipeline satisfies its conditions:

- Code comes from a trusted branch or commit.
- Checks and policies pass.
- The plan was generated successfully and stored securely.
- Required reviews or approvals are complete.
- The target environment is explicitly identified.
- State has not been modified by another process in a way that invalidates the plan.

The apply role should be scoped by account, region, resource scope, and state backend. Do not share a single administrative credential across all modules or environments when permissions can be separated.

## 5. Never grant production credentials to untrusted code

Pull requests can originate from forks or contributors who do not have production access. Pipelines must not expose cloud write credentials, state secrets, or sensitive tokens to untrusted code.

Note that running `terraform init`, provider plugins, external data sources, or repository scripts can also execute code. Therefore, plan jobs on pull requests should:

- Run on isolated runners.
- Never receive an apply role or production credentials.
- Restrict access to secrets and backends.
- Pin and control provider/module dependencies.
- Avoid running arbitrary scripts with runner privileges.
- Use mocked data or credential-free plans where appropriate.
- Only use scoped read credentials when the code source is trusted according to policy.

If a plan needs to query cloud APIs for internal pull requests, explicitly define which branch types and contributors are permitted to receive read credentials. Never assume every pull request is safe simply because the pipeline runs inside the organization's repository.

## 6. Creating a saved plan to apply the exact approved plan

With Terraform, you can generate a plan file:

~~~bash
terraform init -input=false -lockfile=readonly
terraform fmt -check -recursive
terraform validate
terraform plan -input=false -out=deployment.tfplan
terraform show -no-color deployment.tfplan
~~~

After review and approval, the apply job downloads that exact saved plan file and runs:

~~~bash
terraform init -input=false -lockfile=readonly
terraform apply -input=false deployment.tfplan
~~~

When passing a saved plan to `terraform apply`, Terraform executes the stored plan instead of generating a new interactive plan. If state changes invalidate the plan, Terraform may reject the apply; in that case, you must generate a new plan and re-review.

Never generate a second plan inside the apply job and apply it immediately while bypassing review. Doing so means reviewers approved one plan while the pipeline executed another.

### Artifacts must be bound to the exact source

A saved plan should be linked to:

- The commit SHA that generated the plan.
- The trusted repository and branch.
- The workspace or state backend/key.
- The target account, region, and environment.
- The Terraform/OpenTofu version.
- The provider lock file and module versions.
- The input variables and how they were loaded.
- The policy bundle version evaluated against it.
- Creation timestamp and validity expiration.

The apply job must verify this metadata before using the artifact. Never reuse a dev plan for production, or a plan from one commit for a different commit.

## 7. Protecting plan artifacts and sensitive data

Plan files can contain configuration values, resource attributes, and sensitive data. Values marked sensitive may be hidden in terminal output yet remain inside the binary plan file or exported JSON.

Protection principles:

- Store artifacts in a CI artifact store with access controls.
- Allow only authorized pipelines and reviewers to download files.
- Do not attach plans to public pull requests.
- Set short retention periods consistent with audit requirements.
- Delete artifacts per policy once no longer needed.
- Do not print full plan JSON into public logs.
- Never commit state, plan files, or secrets into Git.
- Use encryption and audit logging for artifact storage.
- Prevent plan artifacts from being replaced after approval.

Checksums detect unexpected file modification when verified against an independently stored value. For stronger provenance guarantees, use artifact signing or attestation from a trusted CI system. Storing a checksum alongside the file in a location with the same write permissions is insufficient against an actor who can overwrite both.

## 8. The review process must inspect the actual content

Reviewers need to read the actual changes, not just check for a green pipeline.

Points to examine:

- Count of resources to create, update, replace, and destroy.
- Resources holding persistent data such as databases, buckets, volumes, and backups.
- Changes to IAM, roles, policies, keys, and secret configurations.
- Ingress/egress rules, public IPs, routes, and security groups.
- Region, account, workspace, and environment.
- Changes to encryption, backups, retention, and deletion protection.
- Unknown values on security- or operationally-significant attributes.
- Changes marked as replacements by the provider.
- Any policy exceptions applied.
- Which commit and input variables produced the plan.

A plan with zero destroys can still alter access permissions or expand network exposure. A plan with replacements can cause downtime or data loss. Reviews must assess the significance of each resource change rather than looking only at counts.

## 9. Binding approval to the target environment

Production environments should have a dedicated approval gate in CI/CD. Approvers need to see:

- Target environment and account/region.
- Commit or release being deployed.
- Plan artifact and policy results.
- Change author and accountable owner.
- Replace/destroy actions or security changes.
- Plan creation time and validity status.

For high-risk changes, require an approver different from the pull request author or pipeline triggerer. Exact mechanisms depend on the CI platform, but approvals must be recorded and bound to the specific deployment job.

Do not use a single blanket approval to unlock all environments. Dev may auto-deploy after merge; staging may require lightweight review; production requires a protected environment and authorized approvers.

## 10. Two-stage pipeline example

The example below illustrates general logic without tying to a specific CI platform's exact syntax:

~~~yaml
stages:
  - validate
  - plan
  - review
  - apply
  - verify

validate:
  stage: validate
  script:
    - terraform fmt -check -recursive
    - terraform init -input=false -lockfile=readonly
    - terraform validate

plan:
  stage: plan
  needs:
    - validate
  script:
    - terraform plan -input=false -out=deployment.tfplan
    - terraform show -no-color deployment.tfplan
  artifacts:
    paths:
      - deployment.tfplan
    expire_in: 1 day

apply:
  stage: apply
  needs:
    - plan
  when: manual
  environment:
    name: production
  script:
    - terraform init -input=false -lockfile=readonly
    - terraform apply -input=false deployment.tfplan

verify:
  stage: verify
  needs:
    - apply
  script:
    - ./scripts/verify-infrastructure.sh
~~~

This example illustrates passing the saved plan between jobs and requiring a manual trigger for apply. In a real implementation, add protected environments, per-job cloud permissions, artifact access control, policy checks, commit/environment verification, and concurrency control. Syntax for artifacts, approvals, and environments varies across GitLab CI, GitHub Actions, Azure Pipelines, and other platforms.

Do not place cloud write credentials at the global pipeline level when only the apply job needs them. Credentials should be issued right before the apply step and expire when the job finishes.

## 11. Managing state locking and multiple pipelines

Separating plan and apply does not eliminate state conflicts. Multiple pull requests can generate plans against the same state simultaneously; multiple apply jobs can be triggered close together.

Distinguish between:

- **State locking:** the backend prevents concurrent processes from writing to the same state when locking is supported.
- **CI concurrency:** the pipeline limits how many apply jobs run against the same state or environment.
- **Plan freshness:** a saved plan can become stale when state changes after planning.
- **Deployment ordering:** dependent environments or states must be deployed in sequence.

Use concurrency groups keyed by state key or environment to serialize applies. For production apply jobs, avoid automatically canceling an in-progress apply simply because a new pipeline starts; mid-flight cancellation can leave incomplete cloud operations or state needing inspection.

If a saved plan becomes stale:

1. Stop the apply.
2. Inspect state and the deployment that modified it.
3. Generate a new plan from the current commit/inputs.
4. Re-run policy checks.
5. Re-review and re-approve.
6. Apply the new artifact.

Never force an outdated plan or remove a lock solely to bypass a stale state error.

## 12. Avoiding version and input drift between plan and apply

Plan and apply must run in compatible execution environments. If providers, modules, variables, backend settings, or Terraform versions change between the two jobs, the execution may no longer match the approved plan.

Control:

- Terraform/OpenTofu version.
- Provider versions via lock file.
- Module sources and versions/commits.
- Backend configuration and workspace.
- Input variables and variable files.
- Environment variables affecting providers.
- Policy bundle.
- Runner image or required toolchain.

Use lock files and consistent dependency installation. The apply job should download the exact artifact from the plan job and verify the commit, rather than checking out a mutable branch that may have advanced to a newer commit and applying an older artifact in a different context.

## 13. Distinguishing speculative plans from deployment plans

The two plan types serve different goals:

| Characteristic | Speculative plan on PR | Deployment plan |
|---|---|---|
| Timing | While PR is under review | After merge or on an approved release commit |
| Purpose | Show intended changes and assist code review | Specific plan approved for apply |
| Environment | May use a preview environment or appropriate state | Target environment such as staging/production |
| Permissions | Restricted read; no infrastructure write access | Apply job holds write access after approval |
| Artifact | Preview report, generally not used for apply | Protected saved plan passed to the apply job |
| Validity | May change as branch/state changes | May be rejected if state is no longer compatible |

If an organization wants to approve a plan before merge, it can produce a deployment candidate against the exact target commit with an appropriately locked merge process. However, any change after the plan is approved requires re-evaluation. Do not treat an old speculative plan as open-ended permission to modify production.

## 14. Risk-based approvals

Not every change requires the same level of process.

| Change type | Suggested controls |
|---|---|
| Tags or descriptions with no behavioral impact | Standard review, automated policies |
| Adding stateless compute in dev | May auto-apply after merge if policies pass |
| Network or IAM changes | Specialist review and mandatory policies |
| Database, volume, or encryption key replacement | Dedicated approval, backup/rollback plan |
| Destroying production resources | Independent approval and owner confirmation |
| Backend/state or pipeline permission changes | Platform/security review and migration testing |
| Policy/guardrail changes | Policy tests, independent review, and versioning |

Approval gates should be driven by actions in the plan and resource impact, rather than solely by branch names or labels chosen by the PR author.

## 15. Handling apply failures and partial changes

An apply can fail after some operations have succeeded. For example, a network is created while a database fails due to quota; an instance is replaced while a health check fails; or an API times out after accepting a request.

When an apply fails:

1. Preserve logs along with job, commit, and plan artifact details.
2. Identify which operations succeeded, failed, or have unknown outcomes.
3. Inspect state and actual cloud resource status.
4. Do not blindly re-run the job if doing so could create duplicate resources or conflicts.
5. Generate a new plan to assess post-incident state.
6. Choose to fix and continue, roll back the application, or restore data per runbook.
7. If new changes are needed, create a new plan and review it through the standard workflow.

IaC rollback is not always as simple as reverting a commit. Some changes are not easily reversible, such as data deletion, schema migrations, key rotation, or endpoint changes. Design backup and recovery strategies before deploying such changes.

## 16. Post-apply verification

A successful apply only means Terraform completed management operations according to the provider's responses. It does not prove the entire service is functioning properly.

The verification step should check items appropriate to the system:

- Resources exist in the correct account/region.
- Network routes and security groups meet requirements.
- Databases are reachable and backup policies are active.
- Storage encryption and access policies are correct.
- Instances or nodes are ready.
- Health check endpoints pass.
- Applications handle test requests.
- Monitoring and alerts are receiving telemetry.
- Drift or policy errors do not appear immediately after deployment.

Verification results must be linked to the commit and deployment ID for traceability. If verification fails, the pipeline must transition to a state requiring attention rather than automatically marking the release successful solely because apply exited with code 0.

## 17. Pipeline design checklist

Before enabling a plan/apply workflow, verify:

**Source and environment**

- Which commit generated the plan?
- Are the workspace, backend, account, region, and variable files accurate?
- Are providers, modules, and the toolchain version-pinned?

**Permissions and identities**

- Does the plan job have write permissions to resources?
- Is the apply role scoped by environment/state?
- Are credentials short-lived and issued via identity federation where supported?
- Can pull requests from forks read secrets or obtain tokens?

**Artifacts and review**

- Does apply use the exact saved plan that was reviewed?
- Is the artifact bound to the commit and environment?
- Are the plan and plan JSON protected from public access?
- Are policy results and approvals recorded?
- Does a stale plan force regeneration and re-review?

**Concurrency and recovery**

- Are apply jobs serialized per state?
- Is mid-execution cancellation of apply jobs prevented?
- When an apply partially fails, does the team know where to inspect state and live resources?
- Are backups, runbooks, and post-deploy verification in place?

## 18. Common mistakes

**Using the same credentials for plan and apply.** A bug in code or a pull request could gain permission to modify production. Separate identities and grant write permissions only to the apply job after approval.

**Directly applying a speculative plan from a pull request.** The plan may have come from an untrusted branch or outdated state. Generate a deployment plan from an approved commit and apply that exact artifact.

**Generating a plan in one job, then re-planning in the apply job.** Reviewers approved one set of actions while the pipeline executed another. Pass the saved plan between jobs and validate its integrity.

**Granting secrets to pull requests from forks.** Untrusted code can run scripts or provider plugins to extract data. Restrict permissions and never grant sensitive credentials to untrusted sources.

**Storing plan artifacts publicly.** Plans may contain sensitive data and infrastructure details. Use private artifact storage with least-privilege access and retention limits.

**Ignoring stale plans.** State may have changed after planning. Regenerate and review the plan rather than forcing an outdated plan.

**Failing to limit concurrency.** Two applies can compete for the same state or environment. Use backend locking and CI concurrency keyed by state key.

**Letting the pipeline pick an arbitrary environment.** A change author might target production or another account by mistake. Bind environments to protected configurations and separate approvals.

**Looking only at the apply result.** Infrastructure may be provisioned while the application remains broken. Add health checks and post-deployment verification.

**Treating commit revert as a complete rollback.** Data and resource changes may be irreversible. Prepare backups, migration strategies, and runbooks for each change type.

## 19. Key takeaways

Separating plan from apply creates a clear boundary between evaluating changes and being authorized to modify infrastructure. The plan job validates code, reads required state, generates review evidence, and runs policies with least-privilege permissions. The apply job runs only on trusted commits, after approval, with a scoped write identity, and using the exact approved saved plan.

Protect plan artifacts, bind them to the commit and environment, pin toolchain versions, manage concurrency per state, regenerate plans when stale, and verify services post-deployment. This workflow makes production changes traceable, properly approved, and recoverable when operations fail.
