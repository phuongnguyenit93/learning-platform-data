# Building a Pipeline with Testing, Plan Review, and Applying the Exact Artifact

A safe Terraform pipeline must prove three things before changing infrastructure: the configuration passed testing; an authorized reviewer inspected and approved the exact plan; and the apply command executed the exact artifact that was approved. If a pipeline generates one plan for review and then generates another plan at apply time, actual changes can differ from what the reviewer approved.

This lab builds a commit-to-deployment workflow: validating HCL and modules, running tests, initializing the right backend, generating a saved plan, publishing a human-readable version for review, waiting for approval in a protected environment, and applying the saved binary plan. The pipeline also binds artifacts to the commit, provider lock file, Terraform version, and state identity for full traceability.

## 1. Expected Outcomes

After completing this lab, you will be able to:

- Separate source code checks from steps requiring cloud access.
- Run formatting, validation, unit/module tests, and policy checks before deployment.
- Generate a saved plan using `terraform plan -out`.
- Export plan details so reviewers understand which resources will be created, modified, replaced, or deleted.
- Store the binary plan and metadata as traceable artifacts.
- Use a protected environment or approval gate before production apply.
- Download and apply the exact approved artifact without regenerating plans inside the apply job.
- Detect stale plans, state lock conflicts, and commit mismatches.
- Scope permissions separately for the plan runner and apply runner.

The sample pipeline uses GitHub Actions and AWS OIDC to illustrate one concrete implementation. The same principles for saved plans, review, approvals, and artifacts apply equally to GitLab CI, Azure DevOps, or other CI systems.

## 2. Overall Deployment Flow

~~~text
Pull request
    |
    v
Format / Validate / Unit tests
    |
    v
Policy and security checks on source
    |
    v
Merge into protected branch
    |
    v
Check out merged commit
    |
    v
Init matching backend + workspace
    |
    v
terraform plan -out=tfplan
    |
    +----> terraform show ----> Review plan text
    |
    +----> Manifest + checksum
    |
    v
Package artifact from the same workflow run
    |
    v
Protected environment approval
    |
    v
Download exact artifact
    |
    v
Verify commit / version / checksum
    |
    v
Init same backend + workspace
    |
    v
terraform apply tfplan
    |
    v
Smoke tests / readiness / deployment evidence
~~~

The critical point is that the apply step receives the binary plan from the plan step. Never re-run `terraform plan` inside the apply job and apply a newly generated result.

## 3. Distinguishing Source Checks from Plan Checks

Checks across the pipeline cover different scopes:

| Check | Timing | Objective |
|---|---|---|
| `terraform fmt -check` | Pull request | Catch misformatted HCL |
| `terraform init -backend=false` | Pull request | Download modules/providers without accessing remote state |
| `terraform validate` | Pull request | Validate configuration structure and types |
| `terraform test` | Pull request or CI | Test modules, validations, and behavior via test files |
| Static security/policy checks | Pull request | Catch risky configurations before planning |
| `terraform plan` | Post-merge or trusted environment | Compute changes against state and providers |
| Policy checks on plan | Post-plan | Evaluate actual projected changes in the artifact |
| Approval | After plan is ready | Authorize the exact plan and scope |
| Apply saved plan | Post-approval | Execute the exact reviewed plan |
| Smoke tests/readiness | Post-apply | Verify the service meets operational criteria |

Source checks do not prove cloud APIs will accept every change. Conversely, a successful plan does not replace unit tests, policy checks, or post-deployment smoke tests.

## 4. Organizing the Repository for the Pipeline

A simple layout can look like:

~~~text
terraform-project/
  .github/
    workflows/
      terraform-production.yml
  infra/
    production/
      backend.tf
      providers.tf
      main.tf
      variables.tf
      outputs.tf
      terraform.tfvars
      .terraform.lock.hcl
      tests/
        module.tftest.hcl
  modules/
    network/
    compute/
    application/
  policies/
    production/
~~~

The root module in `infra/production` represents a single state identity. With multiple environments or root modules, each needs clear backend keys, access controls, and pipeline mappings. Never let two pipelines manage the same resource using two separate states.

Never commit `.terraform/`, state files, plan binaries, or credentials to the repository. Commit `.terraform.lock.hcl` to pin provider selections; pin module versions or source references for reproducibility.

## 5. Pinning Terraform and Provider Versions

Plan and apply pipelines must use the exact same Terraform CLI version and provider selections. For example:

~~~hcl
terraform {
  required_version = "~> 1.9"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Versions in the example are illustrative. Use version constraints tested by your project and commit `.terraform.lock.hcl`. In CI, initialize with `-lockfile=readonly` so the pipeline never silently alters the provider lock file.

Never run `terraform init -upgrade` in a routine apply job. Upgrading providers is a dependency change requiring separate review, lock file updates, testing, and fresh plans.

## 6. Identifying Environment and Backend Before Planning

A plan is meaningful only when generated for the exact:

- Repository commit and root module.
- Terraform version and provider lock file.
- Account/project/subscription and region.
- Backend and state key.
- Workspace or state identity.
- Input variables and environment configuration.

Use dedicated root modules/backend keys for production and non-production environments. Keys might look like:

~~~text
terraform/production/terraform.tfstate
terraform/staging/terraform.tfstate
~~~

These are illustrative names. Backends must be configured with locking, versioning, encryption, and IAM per service capabilities. Backend credentials must be supplied via CI identity or secret mechanisms, never placed in public configuration files.

If using workspaces, the pipeline must select the intended workspace prior to planning and record the workspace name in metadata. Never assume the default workspace is always production.

## 7. Designing Permissions for Plan and Apply

Plan and apply do not necessarily require the same level of permissions:

| Runner | Required Permissions | Permissions to Avoid |
|---|---|---|
| Pull request validation | Check out source, fetch providers/modules, run cloud-free tests | Cloud write permissions or reading production state |
| Plan runner | Read state, acquire backend locks, read resources/APIs needed for refresh and planning | Modifying cloud resources when providers can operate read-only |
| Apply runner | Read/write state and execute approved changes | Broad admin rights unrelated to the root module |

Some providers require extra permissions during `plan`, such as reading service metadata or evaluating data sources. Backends also require lock-write permissions even though `plan` does not create cloud resources. Design roles around real provider/backend requirements and validate with least privilege.

Prefer OIDC/workload identity so CI receives short-lived credentials. Avoid long-lived access keys in repositories or shared environment variables. The apply role should be guarded by an environment approval gate and accept assumptions only from trusted workflows and branches.

## 8. Running Tests Before Generating a Plan

A baseline check suite:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false -input=false -lockfile=readonly
terraform validate
terraform test
~~~

`terraform test` can use mock providers for unit tests without provisioning real infrastructure. Integration tests may create temporary resources and require a dedicated sandbox account/project, scoped permissions, naming conventions, cleanup, and budgets. Never run destructive integration tests in a production account.

Additional checks to consider:

- Secret scanning for accidentally committed credentials.
- Static analysis for public exposure, encryption, IAM, and network rules.
- Policy-as-code checks on resource types, regions, tags, and naming.
- Module version and dependency lock verification.
- Guardrails on changes to backend or provider configuration files.

For pull requests from untrusted forks, run only steps requiring no secrets or cloud credentials. Never expose production OIDC roles to workflow code controlled by external contributors.

## 9. Generating a Saved Plan

After source changes merge into the protected branch, the plan job checks out the exact commit and initializes the right backend:

~~~bash
terraform init -input=false -lockfile=readonly
terraform plan \
  -input=false \
  -lock-timeout=5m \
  -out=tfplan
~~~

`-out=tfplan` writes the binary plan to a file. This is the exact artifact to apply after approval. Omitting `-out` prints the plan to the terminal only, leaving the apply job unable to execute that exact plan.

Do not pass `-target` or `-refresh=false` as pipeline defaults just to shorten plans. If special handling is ever needed, document the reason, review skipped scope, and run a full plan afterward.

## 10. Producing a Human-Readable Plan for Review

Binary plans are not human-readable. Use `terraform show` to render text output:

~~~bash
terraform show -no-color tfplan > tfplan.txt
~~~

Reviewers should inspect:

- Resources to be created, updated, replaced, or deleted.
- Changes to critical attributes such as CIDRs, IAM, encryption, public access, and network exposure.
- Any resource showing forced replacement or destroy/create.
- Whether changes match the intended environment and requested scope.
- Output and dependency impacts on downstream consumers.
- Notable unknown or computed values.

The text plan is the review artifact; the binary `tfplan` is the input to `apply`. Never substitute the text file for the binary plan.

## 11. Plans and State Can Contain Sensitive Data

A saved plan can include configuration values, sensitive inputs, and resource details, including values marked `sensitive` in HCL. Marking `sensitive` mainly controls CLI rendering; it does not automatically make plan files or state safe storage.

Therefore:

- Restrict who can download artifacts.
- Use short retention periods aligned with approval windows.
- Never post raw plans publicly or in public PR comments.
- Never print full plan JSON or binary contents to logs.
- Never bundle state snapshots inside artifacts.
- Never treat plan artifacts as a secret store.
- Expire or delete artifacts per CI retention policy.

If a policy engine reads `terraform show -json tfplan`, process the JSON inside a trusted runner, avoid logging the full document, and delete temporary files once evaluation completes.

## 12. Packaging the Artifact with Metadata

The artifact should contain at a minimum:

~~~text
tfplan
tfplan.txt
tfplan.sha256
plan-manifest.txt
~~~

The manifest records the context used to generate the plan, for example:

~~~text
commit_sha=<git commit>
terraform_version=<terraform version>
root_module=infra/production
workspace=default
backend_identity=production-state-key
lockfile_sha256=<hash of .terraform.lock.hcl>
plan_sha256=<hash of tfplan>
workflow_run=<CI run identifier>
~~~

`backend_identity` should be a key name or alias containing no credentials. Never put access tokens, secrets, or state contents into the manifest.

Checksums detect corrupted or altered files in transit. A checksum alone does not prove provenance if an attacker could replace both the file and checksum; combine it with workflow-run binding, CI access controls, commit identity, and provenance/signatures where supported.

## 13. Reviewing and Approving at the Right Gate

Approval must occur after the plan finishes and readable output is available. Approvers need to see:

- The merged commit SHA and pull request.
- Environment, root module, backend identity, and workspace.
- Summary of create/update/replace/destroy counts.
- Full plan text in a secured review area.
- Policy, security, and cost check results.
- Sensitive resources or destructive actions.
- Accountable owner and change window.

Use CI protected environments to require reviewers before the apply job starts. Approvals must bind to the artifact from the same workflow run. If a new commit or new plan arrives, prior approvals must never carry over automatically to the new plan.

## 14. Applying the Exact Approved Binary Plan

The apply job checks out the same commit, initializes the same backend/workspace, and downloads the artifact from the exact workflow run:

~~~bash
terraform init -input=false -lockfile=readonly
sha256sum --check tfplan.sha256
terraform apply -input=false -lock-timeout=5m tfplan
~~~

When passed a saved plan file, `terraform apply` executes the stored plan rather than generating a new one. Never call `terraform apply` without the plan file in this step, as doing so creates or prompts for a different plan.

Before applying, verify the manifest matches the current commit, Terraform version, lock file hash, root module, workspace, and backend identity. If any check mismatches, abort the pipeline and generate a fresh plan.

## 15. Example GitHub Actions Workflow

The workflow below illustrates PR validation and production plan/apply. It uses AWS OIDC for authentication; on other clouds, replace that step with the matching workload identity integration. Adjust Terraform version, role ARNs, region, environment, and root module path to match your tested project setup.

~~~yaml
name: terraform-production

on:
  pull_request:
    paths:
      - "infra/production/**"
      - "modules/**"
      - "policies/**"
      - ".github/workflows/terraform-production.yml"
  push:
    branches: ["main"]
    paths:
      - "infra/production/**"
      - "modules/**"
      - "policies/**"
      - ".github/workflows/terraform-production.yml"

permissions:
  contents: read

concurrency:
  group: terraform-production
  cancel-in-progress: false

jobs:
  validate:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: infra/production
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"
      - name: Format
        run: terraform fmt -check -recursive
        working-directory: .
      - name: Initialize without backend
        run: terraform init -backend=false -input=false -lockfile=readonly
      - name: Validate
        run: terraform validate
      - name: Unit tests
        run: terraform test

  plan:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: validate
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    defaults:
      run:
        working-directory: infra/production
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"
      - name: Authenticate with plan role
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.TF_PLAN_ROLE_ARN }}
          aws-region: ap-southeast-1
      - name: Initialize
        run: terraform init -input=false -lockfile=readonly
      - name: Create saved plan
        run: terraform plan -input=false -lock-timeout=5m -out=tfplan
      - name: Render review file
        run: terraform show -no-color tfplan > tfplan.txt
      - name: Create manifest and checksum
        shell: bash
        run: |
          sha256sum tfplan > tfplan.sha256
          {
            echo "commit_sha=$GITHUB_SHA"
            echo "terraform_version=$(terraform version -json | jq -r .terraform_version)"
            echo "root_module=infra/production"
            echo "workspace=$(terraform workspace show)"
            echo "backend_identity=production-state-key"
            echo "lockfile_sha256=$(sha256sum .terraform.lock.hcl | cut -d' ' -f1)"
            echo "plan_sha256=$(sha256sum tfplan | cut -d' ' -f1)"
            echo "workflow_run=$GITHUB_RUN_ID"
          } > plan-manifest.txt
      - uses: actions/upload-artifact@v4
        with:
          name: production-tfplan
          path: |
            infra/production/tfplan
            infra/production/tfplan.txt
            infra/production/tfplan.sha256
            infra/production/plan-manifest.txt
          if-no-files-found: error
          retention-days: 2

  apply:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: plan
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    defaults:
      run:
        working-directory: infra/production
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"
      - uses: actions/download-artifact@v4
        with:
          name: production-tfplan
          path: infra/production
      - name: Verify plan provenance
        shell: bash
        run: |
          test "$(sed -n 's/^commit_sha=//p' plan-manifest.txt)" = "$GITHUB_SHA"
          test "$(sed -n 's/^workflow_run=//p' plan-manifest.txt)" = "$GITHUB_RUN_ID"
          test "$(sed -n 's/^terraform_version=//p' plan-manifest.txt)" = "$(terraform version -json | jq -r .terraform_version)"
          test "$(sed -n 's/^root_module=//p' plan-manifest.txt)" = "infra/production"
          test "$(sed -n 's/^workspace=//p' plan-manifest.txt)" = "default"
          test "$(sed -n 's/^backend_identity=//p' plan-manifest.txt)" = "production-state-key"
          test "$(sed -n 's/^lockfile_sha256=//p' plan-manifest.txt)" = "$(sha256sum .terraform.lock.hcl | cut -d' ' -f1)"
          test "$(sed -n 's/^plan_sha256=//p' plan-manifest.txt)" = "$(sha256sum tfplan | cut -d' ' -f1)"
          sha256sum --check tfplan.sha256
      - name: Authenticate with apply role
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.TF_APPLY_ROLE_ARN }}
          aws-region: ap-southeast-1
      - name: Initialize same backend
        run: terraform init -input=false -lockfile=readonly
      - name: Verify selected workspace
        run: test "$(terraform workspace show)" = "default"
      - name: Apply reviewed plan
        run: terraform apply -input=false -lock-timeout=5m tfplan
~~~

This workflow is an illustrative skeleton that must be tested and adapted before use. The root module backend must already be configured; OIDC trust policies must restrict repository, branch, and environment. The plan role needs appropriate read permissions on resources/state, while only the apply role holds permissions to modify resources. Because plan artifacts contain sensitive data, restrict access and retention. In production repositories, pin third-party actions by full commit SHA and update them under change control rather than relying on mutable tags.

In the example, the apply job runs in the same workflow run and downloads the artifact by name. If your CI system stores artifacts across runs or requires explicit run identifiers, lock downloads strictly to the originating run rather than fetching the latest artifact by generic name from another run.

## 16. Why Not Regenerate the Plan Inside the Apply Job?

Suppose a reviewer inspects plan A, yet the apply job runs `terraform plan` again and generates plan B. State, data sources, cloud resources, or inputs may have changed in between. The reviewer approved A, while the pipeline executes B.

The right sequence:

1. Plan job generates binary `tfplan`.
2. Review job or human reviewer reads `tfplan.txt`.
3. Approval binds to the artifact from the same workflow run.
4. Apply job downloads that binary.
5. Apply job verifies the manifest and checksum.
6. `terraform apply` receives that exact `tfplan` file.

If the plan is stale, Terraform rejects applying it because state has changed. When that happens, generate a new plan, re-run policy/review checks, and request fresh approval. Never bypass staleness checks to force an old plan through.

## 17. Stale Plan Artifacts and State Changes Between Plan and Apply

A saved plan is a snapshot of configuration, provider selections, inputs, and state serial at creation time. While waiting for approval:

- Another pipeline may apply changes to the same state.
- An operator may modify resources outside Terraform.
- Backend state may be updated or migrated.
- The commit or provider lock file may change.
- The plan artifact may expire.

When state has changed, applying a saved plan is normally rejected because the plan is incompatible with current state. That protection is vital. Generate a fresh plan and re-review instead of passing `-lock=false`, disabling refresh, or manually altering state to force an apply.

## 18. State Locking and Pipeline Concurrency

Remote backend locking prevents concurrent state writes within the same state identity. Pipeline concurrency groups prevent competing runs directly in CI. Both mechanisms complement each other:

- CI concurrency coordinates runs per repository/environment.
- Backend locking protects state even when someone runs Terraform outside CI.
- Cloud API quotas require separate coordination; state locks do not throttle API calls from other states.

Never disable state locking in production pipelines. On lock timeout, inspect the process holding the lock and active workflows. Never run `force-unlock` while an earlier operation could still be writing state.

## 19. Approval Must Protect the Intended Environment

Protected environments can enforce required reviewers, restrict deployable branches, and isolate secrets/environment variables. Configure:

- Allow only protected branches or trusted workflows.
- Assign reviewers accountable for the environment.
- Prevent workflow initiators from self-approving when policy requires separation of duties.
- Tie deployments to exact commits and plan artifacts.
- Include change windows or ticket references when required by organizational policy.

GitHub Environment approval acts as an operational gate. If your organization requires external change management approvals, record those references and evidence in the manifest or deployment record.

## 20. Policy Checks on the Saved Plan

Policies should evaluate actual projected changes rather than source code alone. Convert the binary plan to JSON inside a trusted runner:

~~~bash
terraform show -json tfplan > tfplan.json
~~~

A policy engine can enforce rules such as:

- No unapproved public IPs or public endpoints.
- Encryption enabled on storage and databases.
- IAM policies grant no overly broad privileges outside standards.
- Production resources carry owner and cost center tags.
- No deletion of critical databases, volumes, or backups.
- Regions, SKUs, and network ranges fall within allowlists.

`tfplan.json` can contain sensitive data. Keep it temporary inside the runner, minimize console output, never upload it publicly, and delete it after policy evaluation completes. If policy checks fail, do not advance to the approval gate for apply.

## 21. Post-Apply Verification

A successful apply only tells you the provider completed requested operations per returned responses. Pipelines need service-appropriate smoke tests:

- Check endpoints or health checks.
- Confirm critical resources reach ready status.
- Verify DNS, TLS, or network connectivity when relevant.
- Validate application responses or synthetic transactions.
- Monitor metrics and error rates during an observation window.

Smoke tests should use timeouts and bounded retries to accommodate eventual consistency. If tests fail, mark the deployment for investigation and follow the runbook. Never automatically destroy all newly applied resources, as automated rollback can cause data loss or widen an outage.

## 22. Storing Deployment Evidence

After every run, retain enough metadata to reconstruct decisions:

| Evidence | Purpose |
|---|---|
| Commit SHA | Identifies deployed source |
| Terraform version | Reproduces CLI behavior |
| Provider lock file hash | Identifies provider selections |
| Root module/backend/workspace | Identifies state identity |
| Plan artifact ID and checksum | Identifies the exact reviewed/applied artifact |
| Reviewer and approval timestamp | Traces authorization |
| Apply run ID and outcome | Traces execution |
| Smoke test results | Confirms post-deploy verification |

Never store credentials or state snapshots in deployment evidence. Store artifacts and manifests under organizational retention, access control, and audit policies.

## 23. Handling Pipeline Failures

| Failure Point | Action |
|---|---|
| Format/validate/test fails | Fix source and push a new commit |
| Init fails | Check backend, network, identity, and provider lock |
| Plan fails | Read provider error, state lock, quotas, and resource status |
| Policy fails | Fix configuration or request an exception per policy |
| Approval rejected | Do not apply; revise design or change request |
| Artifact missing/expired | Generate a fresh plan and re-review |
| Checksum/manifest mismatch | Abort apply and investigate provenance |
| Plan stale | Generate a fresh plan, re-run policies, and request new approval |
| Partial apply failure | Inspect current state and cloud inventory; generate a fresh plan before continuing |
| Smoke test fails | Investigate service/network and execute deliberate rollback if appropriate |

Never blindly re-run the entire workflow after an apply failure without inspecting state. Some resources may have been created successfully before a later step failed; a fresh plan reveals the state needing convergence.

## 24. Practice Exercise

Create a small root module in a sandbox environment with a remote backend and a low-risk resource, such as a bucket or network component containing no real data. Perform the following:

1. Pin Terraform and provider versions and commit the lock file.
2. Write a module or resource with variable validation and outputs.
3. Add at least one test file using a mock provider if appropriate.
4. Open a pull request and automate `fmt`, `init`, `validate`, and `test`.
5. Merge into a protected branch in your practice repository.
6. Generate a saved plan and a text review file.
7. Verify the manifest containing commit, version, backend identity, and checksum.
8. Wait for approval on a protected sandbox environment.
9. Download the artifact and apply the exact binary plan.
10. Run smoke tests and save deployment evidence.
11. Change an attribute to generate a new plan and observe the review workflow.
12. Create another valid change in state before applying a saved plan to safely observe stale-plan protection in a test environment.

Do not simulate stale plans by editing state JSON or disabling locking. Use another legitimate apply against the same state so the state serial increments, then observe Terraform rejecting the outdated plan.

## 25. Acceptance Criteria

- [ ] Pull requests run `fmt`, `init`, `validate`, and `test`.
- [ ] Pull requests require no cloud write credentials.
- [ ] Plan job checks out the exact merged commit.
- [ ] Plan job uses the intended backend and workspace.
- [ ] Binary saved plan is generated cleanly.
- [ ] Human-readable plan text is available to reviewers in a secured area.
- [ ] Artifact includes plan, manifest, and checksum.
- [ ] Manifest binds the artifact to commit, Terraform version, and lock file hash.
- [ ] Protected environment requires approval prior to apply.
- [ ] Apply job downloads the artifact from the exact workflow run.
- [ ] Apply job verifies manifest and checksum.
- [ ] Apply job initializes the same backend/workspace and enforces locking.
- [ ] Apply command receives the approved binary plan.
- [ ] Plan is never regenerated inside the apply job.
- [ ] Stale plans halt execution and require a new plan and review.
- [ ] Smoke tests and deployment evidence are recorded.

## 26. Best Practices

Split the pipeline into source checks, plan generation, review/approval, apply, and post-deploy verification. Plans are generated once commits merge into a trusted branch; artifacts must bind to the commit, Terraform version, provider lock file, and state identity. Reviewers read the text plan in a secure location, while the apply job executes the binary plan from that exact workflow run.

Treat plan artifacts as sensitive data, restricting access and retention windows. Use OIDC/workload identity with separate permissions for plan and apply; guard production with protected environments and state locking. Whenever state changes, an artifact expires, or metadata mismatches, generate a fresh plan and re-review.

A compliant pipeline does not end with a successful `terraform apply`. It must also prove the configuration was tested, the plan was approved, the exact artifact was executed, and post-deployment outcomes were verified and recorded.
