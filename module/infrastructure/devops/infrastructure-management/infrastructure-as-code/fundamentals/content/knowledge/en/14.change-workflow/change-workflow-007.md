# Binding Approvals to the Exact Configuration Version and Environment

In an Infrastructure as Code (IaC) workflow, a change typically moves through multiple steps: editing code, reviewing a pull request, generating a plan, approving deployment, applying, and verifying post-deployment. These steps only form a reliable workflow when approvers know precisely **which code**, **which change plan**, and **which environment** will be applied.

If a reviewer inspects a plan generated from commit A while the pipeline applies commit B, the approval decision is no longer bound to the actual change. Likewise, a plan approved for staging cannot serve as authorization to deploy to production; a plan generated with stale state or old input variables may no longer be valid by apply time.

Therefore, IaC approval must bind to a specific deployment identity set: source code version, dependencies, inputs, state, workspace, target identity, account or project, region, and plan artifact. After approval, the pipeline must apply the exact reviewed artifact in the exact confirmed context.

## Distinguishing Code Approval and Deployment Approval

An IaC change normally requires at least two decisions serving different purposes.

| Approval Type | What Reviewers Assess | Core Question |
| --- | --- | --- |
| Code review | Diffs of configuration, modules, policies, default variables, and tests | Is the proposed change correct, safe, and aligned with design? |
| Deployment approval | Specific plan, target environment, resource scope, timing, and risk | Is applying this exact plan to this exact environment approved? |

Code review does not inherently prove the final plan will be safe. The exact same source code can produce different plans when input variables, providers, state, data source results, or target environments change.

Conversely, a reasonable-looking plan does not replace code review. Reviewers need to understand configuration origins and proposed changes. For production environments, the two decisions should be recorded separately or at least clearly distinguished in the approval system.

## Identity Manifest of a Deployment

A deployment should be described by a manifest or metadata attached to the plan artifact. Required fields depend on the system, but commonly include:

| Component | Information to Record | Purpose |
| --- | --- | --- |
| Source code | Repository, commit SHA, pull request, or release ID | Identify the exact deployed configuration |
| Modules | Registry version or Git ref/commit of modules | Prevent fetching module contents different from what was checked |
| Terraform | CLI version and runner platform | Keep the execution environment reproducible |
| Providers | `.terraform.lock.hcl` and selected checksums/dependencies | Identify providers used during planning |
| Inputs | Var file names, file hashes, allowed environment variables, and secret version IDs | Identify data that produced the plan without writing secret values into the manifest |
| State | Backend, bucket/container, state key, and workspace | Identify the state against which the plan was generated |
| Environment | dev, staging, or production | Bind the decision to the deployment target |
| Infrastructure target | Account, project, or subscription; region/zone if applicable | Prevent applying to the wrong management scope |
| Identity | Role/service account or workload identity used | Trace execution permissions and verify target |
| Plan artifact | Artifact name, ID, SHA-256, and creation timestamp | Ensure apply uses the exact reviewed plan |
| Policy | Policy bundle version and check results | Identify the ruleset that evaluated the plan |
| Approval | Approver, timestamp, environment, and plan hash | Prove who approved which exact contents |

Do not include secret values in the manifest. If a secret affects the plan, record the secret identifier or version used if supported by the system; secret values themselves must remain protected in the secret manager and plan artifact.

Example of a condensed manifest:

```json
{
  "repository": "acme/platform-infrastructure",
  "commit_sha": "7a91d0e4c2b6f83a7c1d5e9f0a2b4c6d8e0f1234",
  "environment": "production",
  "terraform_version": "1.9.8",
  "workspace": "default",
  "backend_key": "production/network/terraform.tfstate",
  "account_id": "333333333333",
  "region": "ap-southeast-1",
  "lockfile_sha256": "<sha256-of-terraform-lockfile>",
  "plan_sha256": "<sha256-of-saved-plan>",
  "policy_bundle": "infra-policy-3.2.0"
}
```

These values only illustrate structure. Real manifests must be generated automatically by the pipeline from verified configuration sources; never allow users to manually enter account, workspace, or plan hashes to bypass checks.

## Binding a Plan to the Exact Source Code Version

### Use Immutable Commits Instead of Branch Names

Branch names like `main`, `release`, or `feature/network-change` are movable pointers. After a plan is generated, a branch may receive new commits. If the apply job merely checks out a branch name, it may run on code different from what was reviewed.

Pipelines should record the commit SHA and check out that exact commit in both the plan generation step and the apply step. Pull requests should be merged or generate a merge commit per repository policy before producing an official deployment plan.

An easily overlooked case is when a plan is generated from a pull request commit, yet upon merge, the repository creates a different merge commit. If the post-merge commit differs from the commit used to create the plan, generate a new plan on the actual deployment commit and review again. Do not carry old approvals over to a different commit simply because the changes look similar.

### Pin Dependencies and Tools

The main repository's commit alone is insufficient to determine the full configuration. Registry modules, Git modules, providers, and validation tools can also change.

- Pin Registry modules with an exact `version`.
- Pin Git modules with protected tags or commit SHAs.
- Use `.terraform.lock.hcl` to preserve vetted provider selections.
- Declare `required_version` and provider constraints intentionally.
- Pin policy bundle versions, deployment scripts, and runner images when they affect plan/apply decisions.

Note that `.terraform.lock.hcl` locks provider selections; it does not replace pinning module versions. If a module references a continuously changing branch, the same root configuration commit can still pull different module contents on subsequent runs.

### Identify Inputs Used

A plan can depend on `.tfvars` files, CI variables, data sources, values fetched from a secret manager, or environment metadata. The pipeline should record names and hashes of non-secret input files, plus secret version IDs if available. Never write secret values to logs or manifests.

If an input variable changes after the plan was created, the approved plan no longer represents the new configuration. Generate a new plan, present the updated impact, and require fresh approval.

## Binding Approval to the Exact Target Environment

### An Environment Name Is Not Enough to Identify the Target

Setting `environment = "prod"` in a variables file is merely an input. It does not prove the provider is connecting to the real production account. Default credentials, profiles, role assumptions, or environment variables on the runner could point to a different account.

Before creating a plan and before applying, the pipeline must verify:

- Actual account ID, project ID, or subscription ID.
- Role or service account in use.
- Region and provider aliases.
- Backend, state key, and workspace.
- Root module and input variable set.
- Protected or approved CI/CD environment.

On AWS, the `aws_caller_identity` data source can read the account ID and ARN currently used by the provider. On Azure or Google Cloud, use equivalent mechanisms to verify the subscription or project. If actual values differ from expected values, the pipeline must halt before apply.

### Separate Roles by Environment

Roles used for dev, staging, and production should have separate scopes. Production roles should only be granted to protected pipelines and deployment environments. Trust policies must constrain repository, branch, workflow, or appropriate OIDC claims to prevent an arbitrary pull request from assuming a production role.

Plan and apply roles can be separated if the platform allows. While a plan role typically needs read access to state and resources, only the apply role holds write permissions to modify resources. Separating them limits the privileges of validation jobs and deployment jobs.

### Distinguish State and Environment

A single backend can hold multiple states or workspaces. Approval must specify which state is affected. Saying only "production" is insufficient when the same environment has multiple root modules such as network, database, and application.

For instance, `production/network/terraform.tfstate` and `production/application/terraform.tfstate` are two distinct management scopes. Approval for a network change does not automatically authorize applying the application state.

Terraform CLI workspaces must also be recorded. Workspaces are not strong security boundaries; therefore, critical environments should have dedicated backends, permissions, and roles, and the pipeline must verify the selected workspace.

## Creating a Saved Plan for Approval

Terraform can save a plan to a file using the `-out` option:

```bash
terraform init -input=false -lockfile=readonly
terraform workspace select production
terraform validate
terraform plan -input=false -out=tfplan
```

`tfplan` is a saved plan containing the computed plan plus data needed to apply it. After review and approval, apply that exact file:

```bash
terraform apply -input=false tfplan
```

When passed a saved plan, Terraform applies the stored plan rather than interactively creating a new one. This is a critical way to ensure the apply step executes the exact reviewed content.

Do not run `terraform apply` without a saved plan in production deployments when policy requires approving a specific plan. If the apply job generates a fresh plan after approval was granted, approvers cannot know which actions they actually authorized.

### Publishing the Plan for Human Review

A human-readable rendering can be generated:

```bash
terraform show -no-color tfplan > tfplan.txt
```

Reviewers must inspect counts of resources created, updated, replaced, and destroyed; critical attributes; changes to permissions, networking, firewalls, backups, encryption, and data; and all policy warnings. Replacement or deletion of resources with stateful data must be clearly justified.

`tfplan.txt` helps humans read the plan but does not replace the binary saved plan during apply. If multiple representations exist, they must be bound to the same artifact ID or plan hash to avoid reviewing one file and applying another.

## Protecting Plan Artifacts and Manifests

Saved plans can contain sensitive input values, configuration data, and state information. Marking values `sensitive` in HCL does not make the plan file safe for public exposure.

Measures to enforce:

- Store plans in a private artifact store, encrypted at rest and in transit.
- Restrict plan read permissions to required reviewers and apply jobs.
- Set short retention periods per policy; delete artifacts upon expiration or when superseded.
- Never commit plans to Git or publish them to public artifacts.
- Never print JSON plan contents or sensitive variables to general logs.
- Compute SHA-256 for the saved plan and store the hash in manifests and approval records.
- Use immutable artifact IDs or signing/attestation mechanisms if supported by the platform.
- Protect manifests and audit logs against unauthorized modification.

Example hash calculation in an environment with `sha256sum`:

```bash
sha256sum tfplan > tfplan.sha256
```

Before apply, re-verify:

```bash
sha256sum -c tfplan.sha256
```

If the hash mismatches, do not apply. Determine whether the artifact was swapped, mis-downloaded, or corrupted, then regenerate the plan and follow the approval workflow again.

## Approval Workflow Bound to Plan and Environment

A pipeline can be organized into the following stages:

```text
Pull Request
    |
    v
Code review and automated checks
    |
    v
Merge to protected branch
    |
    v
Pin deployment commit SHA
    |
    v
Select environment + verify account/region/state
    |
    v
Terraform plan -> policy checks -> saved plan
    |
    v
Manifest + plan hash + human-readable plan
    |
    v
Authorized approver reviews exact plan and environment
    |
    v
Approval record binding commit + plan hash + target
    |
    v
Apply job performs final artifact and context verification
    |
    v
terraform apply saved-plan
    |
    v
Post-deployment verification + audit logging
```

### Step 1: Review and Pin Source Code

Pull requests must be reviewed per repository rules. Upon merge, the pipeline records the exact commit SHA being deployed. If the workflow uses a merge queue or release tag, record the final commit checked out by the deployment job.

### Step 2: Identify Environment and Context

The pipeline selects the environment via protected configuration rather than trusting an arbitrary value from a pull request. It initializes the backend, selects the workspace, assumes the role, and verifies account/project/subscription, region, and state key. If any component mismatches the expected manifest, stop before planning.

### Step 3: Generate and Store the Plan

The pipeline uses the exact commit, Terraform version, provider lockfile, module refs, and inputs identified to generate the saved plan. It then produces the human-readable view, manifest, hash, and policy results. Artifacts are stored together under an immutable deployment ID.

### Step 4: Approve the Exact Artifact

Approvers must see the target environment, account/project, region, state, commit, plan hash, creation timestamp, validity window, and action summary. Approval must reference the specific artifact ID or hash. A generic approval for "deploy production" without specifying a plan makes it difficult to prove what content was authorized.

### Step 5: Apply the Exact Saved Plan

The apply job downloads the exact approved artifact, verifies its hash, checks out the exact commit, and re-establishes the exact environment. The job re-verifies identity and target, then applies the saved plan. Never silently generate a new plan between approval and apply.

### Step 6: Verify and Record

After apply, the pipeline records results, execution identity, commit, plan hash, approver, timestamps, and affected resources. Perform necessary checks on health, endpoints, logs, metrics, and state. Apply succeeding does not replace application-layer service verification.

## Illustrative CI/CD Workflow Example

The YAML below is pseudocode illustrating relationships between jobs. Key names and approval syntax depend on the CI/CD platform your organization uses.

```yaml
jobs:
  plan-production:
    environment: production-plan
    steps:
      - checkout:
          commit: $DEPLOY_COMMIT_SHA
      - setup-terraform:
          version: "1.9.8"
      - authenticate:
          identity: production-plan-role
      - verify-target:
          account: "333333333333"
          region: "ap-southeast-1"
          state_key: "production/network/terraform.tfstate"
      - run: terraform init -input=false -lockfile=readonly
      - run: terraform workspace select production
      - run: terraform validate
      - run: terraform plan -input=false -out=tfplan
      - run: terraform show -no-color tfplan > tfplan.txt
      - run: sha256sum tfplan > tfplan.sha256
      - publish-artifact:
          files: [tfplan, tfplan.txt, tfplan.sha256, manifest.json]
          immutable: true

  approve-production:
    needs: plan-production
    protected-environment: production
    review:
      artifact: exact-output-from-plan-production
      require-plan-hash: true

  apply-production:
    needs: approve-production
    environment: production
    steps:
      - checkout:
          commit: $DEPLOY_COMMIT_SHA
      - setup-terraform:
          version: "1.9.8"
      - authenticate:
          identity: production-apply-role
      - verify-target:
          account: "333333333333"
          region: "ap-southeast-1"
          state_key: "production/network/terraform.tfstate"
      - download-approved-artifact:
          id: exact-output-from-plan-production
      - run: sha256sum -c tfplan.sha256
      - run: terraform init -input=false -lockfile=readonly
      - run: terraform workspace select production
      - run: terraform apply -input=false tfplan
```

This pseudocode assumes the pipeline supports immutable artifact handoff between jobs and supplies `DEPLOY_COMMIT_SHA` from a trusted source. In real implementations, ensure the apply job verifies that commit, plan hash, and metadata in the approval record match the downloaded artifact. Do not allow operators to override artifact IDs or targets via uncontrolled parameters.

## Stale Plans and Conditions Requiring Re-Approval

Approvals are not valid indefinitely. A plan can lose validity when state changes, inputs change, or the target environment no longer resembles planning time.

### State Changed While Awaiting Approval

Terraform holds a lock while generating the plan and releases it when the command finishes; the lock is not held across human review wait time. Another pipeline may apply first. When applying a saved plan, Terraform validates the plan against current state and may reject it if state changed.

When a plan becomes stale, do not use `-lock=false`, do not force-unlock to bypass checks, and do not try to reapply the same artifact. Generate a new plan from current state, review the new impact, and require re-approval.

### Source Code or Inputs Changed

If commit, module refs, provider lockfile, variable files, policy bundles, or configuration values affecting the plan change, the old artifact no longer represents the new configuration. Regenerate the plan and attach a new approval.

### Environment or Identity Changed

If account, project, subscription, region, workspace, backend key, or execution role changes, treat it as a different deployment target. An old approval must never transfer to a new target, even if the environment name is still `production`.

### Plan Expired

Set validity windows for plans based on environment volatility. A production plan waiting too long may no longer reflect live state. Upon expiration, the pipeline should require generating a new plan and re-approving instead of using the old artifact.

## Concurrency and Deployment Ordering

Two applies targeting the same state must be serialized via backend state locking and CI/CD concurrency groups. If another pipeline modifies state while a plan awaits approval, the saved plan can become stale. Generate a new plan and re-review.

Different states can run in parallel if they have no operational dependencies. However, if a network state supplies outputs to an application state, the pipeline must coordinate ordering between the two units. Application approval must reference the exact network output version or release it consumes.

Do not hold state locks during human approval wait times. Instead, use saved plans, check state freshness at apply time, and require replanning when no longer valid.

## Permissions and Approval Responsibilities

Change author, code reviewer, deployment approver, and execution identity can be distinct roles. For production or high-risk changes, organizations may require an approver independent of the change author.

A simple responsibility matrix:

| Role | Responsibility | Evidence to Retain |
| --- | --- | --- |
| Change author | Explain objective, scope, and risk | Pull request, commit, and change description |
| Code reviewer | Assess configuration and tests | Review decision bound to commit |
| Plan reviewer | Assess specific actions in the plan | Plan artifact ID/hash and comments |
| Environment approver | Authorize deployment to assigned environment | Approval record bound to environment and plan hash |
| Pipeline identity | Execute approved plan with granted permissions | Role/subject, run ID, and apply logs |
| Operator | Verify health and handle post-deployment tasks | Health check results, incidents, and completion sign-off |

Not all changes require multi-tier approval. Controls can be scaled to risk: dev uses lightweight or automated approval; staging requires peer review; production requires designated approvers and a dedicated apply role. Policies must be explicit and enforced by the CI/CD system.

## Policy Checks Before Approval

Beyond manual review, pipelines can evaluate plans using policy as code. Rules can reject or require extra approval when:

- Creating resources outside allowlisted regions.
- Opening administrative or database ports to the Internet.
- Disabling mandatory encryption, backups, logging, or monitoring.
- Granting overly broad IAM permissions.
- Replacing or deleting critical databases, buckets, or storage resources.
- Modifying accounts, projects, subscriptions, or state keys outside allowed environments.
- Plans contain destroy/replace action counts exceeding thresholds.

Policies should be versioned and recorded in the manifest. If the policy bundle changes after a plan was created, re-evaluate policy results; for changes affecting approval decisions, regenerate or re-evaluate per the updated process.

Automated policy checks do not replace accountable owners for decisions carrying business context. They eliminate changes violating defined rules and highlight risks needing review.

## Audit Trail and Traceability

After every deployment, the organization should be able to answer:

- Which source code was deployed and which commit was used?
- Which module, provider, and policy versions participated?
- Which plan artifact was reviewed and what was its hash?
- Who approved, when, and for which environment?
- Which pipeline run executed apply and using which identity?
- Which backend, state key, workspace, account/project, and region were affected?
- What were the apply results and post-deployment verification outcomes?
- Were there any exceptions or manual actions after deployment?

Logs should be shipped to access-controlled, tamper-evident storage per organizational requirements. Do not log secrets or full state contents in audit logs. Linking commit, plan hash, approval record, and run ID enables investigation without copying sensitive data.

## Anti-Patterns to Avoid

| Anti-Pattern | Risk | Remediation |
| --- | --- | --- |
| Approve pull request then apply current branch | Branch may have moved to another commit | Check out immutable commit SHA |
| Review text plan but apply a different plan file | Decision not bound to executed artifact | Bind plan hash and artifact ID to approval |
| Generic approval for "deploy production" | Unclear which plan, state, or account was approved | Bind approval to specific target and plan |
| Plan staging then apply with production credentials | Impact scope differs from reviewed content | Verify account, region, role, and backend before apply |
| Apply generates a new plan after approval | Executed actions were never seen by approvers | Apply the exact approved saved plan |
| Reuse approval after commit or variables change | Plan no longer represents new configuration | Generate a new plan and require new approval |
| Store `tfplan` in public artifacts | May expose sensitive data | Private artifact store, encrypted, restricted access and retention |
| Rely solely on workspace name | Workspaces do not create security boundaries | Verify backend, role, and target account |
| Allow runner users to pick production role arbitrarily | Can bypass environment policies | Bind role to protected environment and workload identity |
| Bypass stale plan errors by disabling locking | May overwrite state or apply outdated changes | Re-plan, re-review, and re-approve |

## Checklist for Binding Approval to the Exact Configuration

Before permitting apply to a critical environment, confirm:

- Does the deployed commit SHA match the reviewed commit?
- Do modules, providers, Terraform CLI, and policy bundles have fixed versions?
- Do variable files and inputs match the plan creation run?
- Are secrets referenced by appropriate version without exposing values?
- Do backend, state key, and workspace match the approved scope?
- Do actual account/project/subscription, region, and role match the target?
- Does the saved plan have an artifact ID and SHA-256 recorded in the manifest?
- Did approvers inspect the exact plan matching that hash?
- Does the approval record capture approver, timestamp, environment, and plan hash?
- Does the apply job download the exact artifact, verify the hash, and use the exact commit?
- Is state still valid for the saved plan; if stale, was a new plan and approval created?
- Are plan artifacts and logs protected as sensitive data?
- Do concurrency and state locking prevent conflicting applies?
- Are apply results and post-deployment checks saved for auditing?

IaC approval is meaningful only when bound to the exact configuration version and environment. When pipelines pin commits, dependencies, and inputs; generate saved plans; verify state and infrastructure targets; protect artifacts; and require approval based on the plan hash before applying that exact artifact, organizations achieve decision traceability and reduce the risk of deploying something different from what was reviewed.
