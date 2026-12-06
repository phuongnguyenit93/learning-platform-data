# Requiring Approval and Applying the Exact Approved Plan

In a Terraform pipeline, a plan describes the proposed changes to infrastructure at a specific point in time and in a specific environment. Reviewers need to understand which resources will be created, updated, replaced, or deleted before the pipeline is allowed to deploy. Once the plan is approved, the apply step must execute that exact plan so the deployment result matches what was reviewed.

This workflow requires combining saved plans, artifact controls, approval gates, deployment identities, state locking, and plan validity checks. Simply having an Approve button in CI/CD is insufficient if the pipeline subsequently generates a new plan or applies a different commit. The link among source commit, environment, state, plan artifact, and approval decision must be preserved end to end.

## 1. Why Require Approval Before Apply?

Terraform can manage networks, compute, databases, IAM, storage, and many resources directly impacting running services. A mistaken change can disrupt connectivity, replace a database, broaden access permissions, or delete data.

Reviewing a plan before apply confirms the change meets its goal, catches unexpected destroys/replacements, checks impacts on data, networking, security, and cost, verifies the right environment, and records evidence of both the plan and the approver.

Approval must bind to a specific plan. If configuration, state, provider versions, or input variables change after review, the old plan may no longer represent the actions about to execute.

## 2. Distinguishing Plans for Review from Plans Used for Apply

In CI/CD, there are typically two types of plans:

| Plan Type | Purpose | Can It Be Used to Apply? |
|---|---|---|
| Speculative plan | Lets pull requests preview proposed impact | Normally not used as a production artifact |
| Saved plan | Created via `terraform plan -out=...` and saved as an artifact | Can apply that exact file if still valid |

A pipeline can generate a speculative plan for each pull request so reviewers evaluate early. After merging into the deployment branch, a protected pipeline generates a saved plan in the target environment, passes that plan through review/approval, and applies the exact approved artifact.

Never use a plan from a test branch or unmerged pull request to deploy production. The applied source commit must be the exact commit tested and approved under release policy.

## 3. End-to-End Flow from Commit to Apply

~~~text
Pull request / Change request
          |
          v
Static checks and tests
          |
          v
Merge / protected deployment ref
          |
          v
Initialize exact backend and workspace
          |
          v
Create saved plan artifact
          |
          v
Policy checks and human review
          |
          v
Protected approval gate
          |
          v
Verify commit, environment and artifact
          |
          v
Apply the approved saved plan
          |
          v
Post-apply verification and audit record
~~~

Static checks verify configuration quality; the plan shows the actions; policies and reviewers assess risk; the approval gate grants permission to proceed; apply executes the approved artifact; post-apply verifies real-world results.

## 4. Standardizing the Environment Before Generating a Plan

Before running, the pipeline must identify the root module, Terraform CLI version, backend type/key, workspace, provider source/version, account/project/subscription, region, input variables, provider identity, commit SHA, and module dependencies.

Example verification commands:

~~~bash
terraform version
terraform workspace show
terraform providers
~~~

If the pipeline uses workspaces, explicitly select the workspace matching the environment and verify it with `terraform workspace show`. If using a dedicated backend key per environment, verify the right key is initialized. Do not infer the environment solely from branch name or job name.

Provider identity must be verified independently from the workspace. A workspace named `production` does not guarantee the provider points to the production account. With AWS, you can verify the account via the `aws_caller_identity` data source; with Azure or Google Cloud, use the corresponding subscription/project verification mechanism.

## 5. Initializing Dependencies Consistently

The pipeline should use the reviewed lock file to install provider versions consistently:

~~~bash
terraform init -input=false -lockfile=readonly
~~~

`-lockfile=readonly` instructs Terraform not to automatically update `.terraform.lock.hcl` in the job. If provider dependencies do not match the lock file, the pipeline should fail so dependency changes are handled in a separate commit.

If the project uses a remote backend, `terraform init` must initialize the right backend. Never use `-backend=false` in jobs creating saved plans for real environments, as the pipeline would not read state from the target backend.

Keep the same Terraform CLI version, provider lock file, module sources/refs, and configuration across both the plan job and the apply job. If the two jobs use different dependency selections, there is no guarantee apply interprets the plan with the same toolchain.

## 6. Creating a Saved Plan with terraform plan -out

After init and environment verification, generate a saved plan:

~~~bash
terraform plan \
  -input=false \
  -lock-timeout=5m \
  -out=tfplan
~~~

A saved plan contains the specific plan for Terraform to apply. It records configuration, input values, prior state, and computed changes. When passing this file to `terraform apply`, Terraform applies the saved contents instead of computing a new plan from scratch.

Do not generate a plan and save only its text output if the pipeline must guarantee applying the exact reviewed content. Text output is helpful for human reading, while the binary saved plan is the artifact used directly by the apply command.

If a plan has no changes, the pipeline can mark the job as requiring no apply per convention. There is no need to run an empty apply step just to complete the pipeline.

## 7. Displaying the Plan for Reviewers

A saved plan can be displayed with:

~~~bash
terraform show -no-color tfplan
~~~

Reviewers should read the total counts of resources to add/change/destroy, resources slated for replacement, in-place attribute changes, network/IAM/encryption/backup/retention/database settings, dependency chains, output/endpoint changes, drift warnings, and unknown values.

When using JSON for automated checks:

~~~bash
terraform show -json tfplan > tfplan.json
~~~

JSON can expose `resource_changes`, `change.actions`, `before`, `after`, and `replace_paths` for policy engines or review tools to inspect. Never rely solely on total change counts; a single database deletion matters far more than many tag edits.

## 8. Classifying Risk Levels in a Plan

| Indicator | Common Risk | Handling |
|---|---|---|
| Create resource | Cost, quotas, addressing, and new policies | Verify scope and configuration |
| Update in-place | Altered service behavior | Inspect before/after attributes |
| Destroy | Loss of resources or data | Require owner confirmation and check dependencies |
| Replacement | Downtime, changed ID/IP/endpoint, or data loss | Deep review, backups, and cutover plan |
| IAM/policy change | Expanded or narrowed permissions | Security review |
| Network rule change | Altered traffic flows or exposure surface | Network/security review |
| Database/storage change | Data risk, retention, and recoverability | Data owner review |

A policy engine can automatically block destroying a production database or opening ingress to every address. Policy checks do not replace human reviewers; they codify agreed rules into repeatable checks.

## 9. Approval Gates in CI/CD

The approval gate must sit between plan creation/review and the apply step. This gate can be a protected environment, manual approval, deployment approval, or change management system.

An approval request should display the target environment, backend/workspace, commit SHA, pull request/change request, link to a protected plan summary/artifact viewer, counts of create/update/destroy/replacement actions, policy results, plan creator, creation timestamp, and required reviewers.

Do not present merely an Approve button lacking context. Reviewers need access to the saved plan and must know exactly which artifact will be applied upon approval.

## 10. Separating Plan Creator, Approver, and Apply Executor Permissions

Separating duties reduces the risk of a single account creating a change and deploying it without independent review.

| Role | Responsibility | Typically Required Permissions |
|---|---|---|
| Contributor | Proposes HCL changes | Commit/pull request, no production apply permissions |
| Plan runner | Generates plans and reads cloud status | Read required APIs, access backend and locking |
| Reviewer | Evaluates plan and impact | Read plan artifacts, policy results, and source diff |
| Approver | Authorizes deployment | Permission to approve protected environment/change request |
| Apply runner | Executes the approved saved plan | Cloud and backend write access within granted scope |
| Auditor | Inspects evidence and history | Read audit logs, approval records, and artifacts per policy |

Production typically requires an approver independent from the proposer or extra controls for high-risk changes. Specific rules depend on organizational policy.

## 11. Using Short-Lived Deployment Identities

Do not store long-lived access keys in repositories or pipeline variables if the platform supports workload identity/OIDC. The plan runner and apply runner can use separate roles:

- Plan identity has read permissions for resources and necessary backend access.
- Apply identity has create, update, or delete permissions within the environment scope.
- Approvers do not need cloud credentials merely to approve.
- CI tokens only have required repository/artifact access.

Credentials should be short-lived and issued per job. Never share the same long-lived secret across development, staging, and production. If a job is compromised or hijacked, the blast radius must remain bounded.

## 12. Applying the Exact Approved Saved Plan

Once the approval gate passes, the apply runner retrieves the exact reviewed artifact and runs:

~~~bash
terraform apply -input=false tfplan
~~~

When passing a saved plan file, Terraform applies the actions recorded in the file. This command neither generates a new plan nor prompts interactively as `terraform apply` without a plan file does. Therefore, the pipeline approval gate must be the point that decides whether the apply step is allowed to run.

Do not substitute:

~~~bash
terraform apply -auto-approve
~~~

That command generates a new plan from current state and applies it without an interactive prompt; it does not guarantee using the saved plan contents approved by reviewers. In an approval workflow, the apply job must receive the specific plan file and pass it to `terraform apply`.

## 13. Binding Approval to the Exact Artifact

To prevent applying the wrong plan, store metadata alongside the artifact:

| Metadata | Purpose |
|---|---|
| Commit SHA | Pinpoints the exact source that generated the plan |
| Environment | Identifies the target environment |
| Backend/workspace | Identifies the state used by the plan |
| Terraform version | Identifies the CLI that created the plan |
| Lock file hash | Identifies the provider selection |
| Plan file checksum | Detects artifact tampering |
| Run ID | Links the plan to a pipeline run |
| Approval record | Evidence of who approved and when |

Checksums can be generated with:

~~~bash
sha256sum tfplan
~~~

On Windows, you can use `Get-FileHash -Algorithm SHA256`. The apply job recomputes the checksum and compares it against the value stored in protected metadata or manifests.

Checksums detect unintended artifact modification; they do not replace artifact permissions, digital signatures, or build-source verification. Anyone able to modify both the plan and the manifest could swap both. For high-assurance requirements, use immutable artifact stores, provenance, or signatures from a trusted build system.

Saved plans and JSON plans can hold input values, prior state, planned values, and sensitive data. Store them in an access-controlled artifact store with encryption in transit/at rest, short retention, and auditing; never commit them to Git or print full JSON to public logs. Plan summaries shown to reviewers must also scrub secrets and limit infrastructure exposure per policy.

## 14. Do Not Reuse Plans Across Environments

A plan is generated for a specific backend, state, workspace, provider configuration, and input set. Never use a development saved plan to apply to staging or production, even when HCL is identical.

~~~text
development/
  plan artifact: dev.tfplan
staging/
  plan artifact: staging.tfplan
production/
  plan artifact: prod.tfplan
~~~

These are merely example artifact names. Each plan must be generated using the corresponding environment's exact backend/workspace and provider identity, then reviewed/approved under that environment's policy.

## 15. Handling Stale Plans

A saved plan is valid only for the state against which it was created. If state changes after the plan is generated, Terraform may refuse apply because the plan is stale. Changes can stem from another pipeline, manual operations, imports, `state mv`, refresh-only applies, or other deployments.

When apply reports the plan is no longer valid:

1. Stop the apply job and preserve logs/artifacts for investigation.
2. Identify who changed the state or infrastructure and why.
3. Do not use force, edit the saved plan, or bypass the stale check.
4. Generate a new plan against the current state.
5. Re-review the actions and request new approval.
6. Apply the new artifact after approval.

Never treat an old approval as valid for the new plan. Proposed actions may have changed after the state was updated.

## 16. State Locking and Concurrency

Backends supporting locking prevent multiple Terraform operations from writing the same state concurrently. CI/CD also needs pipeline-level concurrency control: two production runs should not generate and apply plans on the same state while another run is deploying. Configure queues or concurrency groups keyed by backend key/workspace.

Never use `-lock=false` to bypass lock conflicts. If a lock remains held due to a dead job, verify the owner and operation status before using an approved force-unlock procedure. Never force-unlock while another Terraform process is still running.

Locking only protects a single state. Two root modules using different states can still manage the same cloud resource; manage ownership and state boundaries to avoid conflicts.

## 17. Source Changes After Plan Approval

If the commit or configuration changes after reviewer approval, the pipeline must not silently apply the old plan. Examples: new commits pushed to the pull request, changed module sources/provider lock file, altered var-files, changed backend/workspace or provider identity, or the pipeline checking out the wrong branch.

The apply job must check out the exact commit that produced the plan and verify metadata before applying. If source differs from the approved commit, invalidate the approval and require a new plan. Do not check branch names alone; use the commit SHA to verify exact source.

## 18. Risk-Based Approval Workflows

| Risk Level | Examples | Suggested Approval |
|---|---|---|
| Low | Tags, descriptions, non-sensitive outputs | One infrastructure reviewer |
| Medium | Instance sizes, subnets, application policies | Infrastructure reviewer and service owner |
| High | IAM privileges, firewall ingress, encryption, database parameters | Infrastructure/security or data owner |
| Very High | Destroying production databases, core networking, key material | Two independent approvers and a change window |

The matrix must align with organizational standards. Policy-as-code can automatically block disallowed actions, though reviewers still need to evaluate business context and recoverability.

## 19. General Pipeline Example

The example below illustrates job structure without tying to a specific CI vendor:

~~~yaml
stages:
  - validate
  - plan
  - approve
  - apply

validate:
  script:
    - terraform fmt -check -recursive
    - terraform init -backend=false -lockfile=readonly
    - terraform validate

plan_production:
  environment: production
  script:
    - terraform init -input=false -lockfile=readonly
    - terraform workspace select production
    - terraform plan -input=false -lock-timeout=5m -out=tfplan
    - terraform show -no-color tfplan
  artifacts:
    paths:
      - tfplan
    expire_in: 1 day

approve_production:
  when: manual
  needs:
    - plan_production

apply_production:
  environment: production
  needs:
    - job: plan_production
      artifacts: true
    - job: approve_production
      artifacts: false
  script:
    - terraform init -input=false -lockfile=readonly
    - terraform workspace select production
    - terraform apply -input=false tfplan
~~~

This is pseudoconfiguration illustrating dependencies between jobs. Syntax for `stages`, `needs`, `when`, `artifacts`, and approval gates varies across CI platforms; map them to official mechanisms of the system in use.

A real pipeline must add pinned commit checkout, account/provider identity verification, secure artifact transfer between jobs, checksum verification, plan/apply permission separation, concurrency groups, policy checks, and stale plan handling. Do not use this minimal example as a production pipeline without adding those controls.

## 20. Do Not Run Untrusted Pull Requests with Production Permissions

Pull requests from forks or untrusted sources can alter workflows, scripts, or Terraform code. Never grant production credentials to jobs running unreviewed code.

A safe model:

- Pull request jobs run only static validation and tests needing no sensitive credentials.
- If speculative plans are needed, use restricted read permissions in an isolated environment or mock data.
- Production saved plans are generated only from protected branches/refs and trusted workflows.
- Apply runs only via a protected environment after approval.
- Do not let contributors modify workflows to bypass approval gates.

Protecting CI configuration is just as important as protecting HCL. A workflow with production apply permissions that can be modified by untrusted code becomes a path to bypass approval controls.

## 21. Audit Trails and Deployment Evidence

After every apply, store sufficient evidence to answer who created the plan, from which commit, for which environment/backend/workspace; what checksum/provenance the plan artifact had; which policies ran; who reviewed and approved; which run ID/change request the approval bound to; which identity the apply job used; whether apply succeeded or failed; and what post-apply verification confirmed.

Audit records must be stored in a system with access control and appropriate retention. Do not store full state or plan JSON in audit logs if metadata and summaries suffice; minimize replication of sensitive data.

## 22. Handling Failed Apply After Approval

If apply starts but fails mid-run, state and infrastructure may have partially changed. Do not re-run blindly or reuse the old plan.

1. Preserve logs and identify the last executed resource/action.
2. Inspect current state and remote infrastructure.
3. Verify whether the state lock was released.
4. Run a new plan to determine remaining status.
5. Evaluate partially created resources, replacements, or affected dependencies.
6. Create a new change plan and re-review/re-approve if new actions exist.
7. Apply only after understanding the state and having a recovery plan.

Terraform apply can write state during execution. Thus, a failed apply does not mean every resource stayed unchanged. Always inspect state and the cloud before the next run.

## 23. Post-Apply Verification

After apply succeeds, the pipeline should re-run `terraform plan` to detect any remaining changes; verify critical resources via state or provider/API; test endpoints, network connectivity, and health checks; verify encryption, backups, retention, and IAM policies; check monitoring/logs and alerts; and record required outputs without exposing secrets.

A post-apply plan does not replace functional application checks. For database, network, or load balancer changes, test actual behavior relied upon by service consumers.

## 24. Common Errors in Approval/Apply Workflows

| Symptom | Common Cause | Resolution |
|---|---|---|
| Apply creates a new plan after approval | Apply job runs `terraform apply` without passing saved plan | Pass the exact approved plan file |
| Plan artifact missing in apply job | Artifact not passed or retention expired | Use artifact dependencies and appropriate retention |
| Plan stale | State changed after plan creation | Create a new plan and require new approval |
| Applied to wrong environment | Backend/workspace/provider identity unverified | Verify metadata and account identity before apply |
| Provider versions differ between plan/apply | Inconsistent lock file or CLI version | Use the same commit and `-lockfile=readonly` |
| Approval not bound to plan | Gate approves generic job only | Bind approval to run ID, commit, and plan checksum |
| Two pipelines run concurrently | Missing concurrency control | Serialize by backend key/workspace |
| Reviewer cannot view contents | Improper artifact permissions or reporting | Grant minimal read access and display safe plan summary |
| Secrets appear in logs/artifacts | Plan/JSON contains sensitive data | Protect artifacts, filter logs, and rotate if leaked |
| Apply fails mid-run | API, quota, provider, or resource dependency issue | Inspect state/remote, then generate a new plan |

## 25. Pre-Approval Checklist

Reviewers should confirm:

- [ ] Correct repository, commit SHA, and change request.
- [ ] Correct environment, backend key, and workspace.
- [ ] Provider identity points to the right account/project/subscription.
- [ ] Terraform CLI and provider lock file match expected versions.
- [ ] Plan artifact was generated from exact source and unaltered.
- [ ] All creates/updates/destroys/replacements are explained.
- [ ] No unintended destroys or replacements exist.
- [ ] IAM, networking, encryption, and data impacts are properly reviewed.
- [ ] Mandatory policy checks and tests passed.
- [ ] Backup, rollback, or cutover plan exists where needed.
- [ ] Reviewer holds required authority and independence per policy.

## 26. Pre-Apply Checklist

The apply runner must confirm:

- [ ] Approval gate completed for the exact run and exact artifact.
- [ ] Exact commit SHA that created the plan is checked out.
- [ ] Backend, workspace, and provider identity remain correct.
- [ ] Terraform CLI and `.terraform.lock.hcl` match the plan job.
- [ ] Saved plan exists, checksum/provenance is valid, and artifact is unexpired.
- [ ] No other deployment altered state after planning.
- [ ] State lock operates normally.
- [ ] Apply command passes the exact approved saved plan.
- [ ] Logs and artifacts are protected.
- [ ] Post-apply verification and result notification exist.

## 27. Best Practices

Always generate a saved plan with `terraform plan -out`, display its contents to reviewers, and bind approval to the exact commit, environment, backend/workspace, and plan artifact. After approval, the apply job must pass that exact plan file to `terraform apply`. If state or source changes make the plan stale, generate a new plan and re-review rather than forcing the old artifact.

Separate contributor, plan runner, approver, and apply runner permissions; prefer short-lived credentials; protect saved plans as sensitive data; use locking and concurrency controls to prevent multiple pipelines writing the same state. Record approvals, artifact provenance, and apply results for auditability.

Approving and applying the exact plan makes a Terraform pipeline explainable from source change to infrastructure action. When plan, approval, and apply are tightly linked, teams reduce the risk of deploying to the wrong environment, avoid unreviewed changes, and maintain clear control over production.
