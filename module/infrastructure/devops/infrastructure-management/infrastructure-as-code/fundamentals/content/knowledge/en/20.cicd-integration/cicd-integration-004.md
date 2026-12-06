# Executing the Exact Approved Code, Parameters, and Output

In an Infrastructure as Code (IaC) workflow, a reviewed plan is only valuable if the apply step executes the exact content that was inspected. If a pipeline generates a plan from one commit but applies from a branch that has since changed, uses a different parameter set, switches backends, or downloads the wrong artifact, the approval decision is no longer tied to the actual change.

The goal of secure CI/CD integration is to maintain a verifiable link across source code, module/provider versions, environment parameters, state, plan, approval, and apply results. Every step must record input identifiers and produce artifacts with clear provenance. Whenever any critical component changes, the pipeline must re-evaluate and require appropriate review.

## 1. Why must you execute the exact approved content?

An IaC change is not defined solely by `.tf` files. The outcome also depends on:

- The commit and repository contents at the time the plan was generated.
- Terraform/OpenTofu, provider, and module versions.
- Variable files, environment variables, and CLI arguments.
- Workspace, backend, state, and cloud identity.
- Data read by data sources/providers at plan time.
- Policies, approvals, and the generated plan artifact.

If any factor changes between review and apply, the actual outcome may differ from what the approver inspected.

For example, a pull request is reviewed with `instance_type = "t3.small"`, but the apply pipeline pulls a newer production variable file containing `instance_type = "m7i.large"`. Even though the commit is unchanged, parameters changed and deployment cost may differ substantially. Similarly, if apply runs `terraform plan` again instead of using the approved saved plan, the new plan may contain unreviewed replace or destroy actions.

## 2. Defining the deployment input set

Before running a plan, the pipeline must determine a complete input set. Think of this as the "deployment input set" for a deployment run.

| Component | Identifier to record | How to keep stable |
|---|---|---|
| Source code | Commit SHA and repository | Check out exact commit; never re-checkout a mutable branch in the apply job |
| IaC modules | Registry version or immutable Git ref | Pin immutable version/tag or commit SHA |
| Terraform/OpenTofu | CLI version | Fix version in toolchain |
| Providers | Resolved versions | Commit `.terraform.lock.hcl` and verify checksums |
| CI runtime | Container/runner image digest or image version | Use pinned images, avoid `latest` tags |
| Environment parameters | Variable file name and version, or parameter set digest | Store in Git or managed, reviewed artifacts |
| Secrets | Secret reference and version/rotation metadata where applicable | Fetch from secret manager with short-lived credentials; never print secret values to logs |
| Root module/backend | Root module path, workspace, backend key, and account/project | Verify prior to plan and apply |
| Policy | Policy bundle/version and evaluation result | Pin version and bind result to the plan |

Not every value needs to be printed verbatim in reports. Secrets must be referenced by ID or version, never logged. However, the pipeline needs enough metadata to prove apply used the exact approved secret source and environment.

## 3. Checking out the exact commit, not a mutable branch

Branch names like `main`, `release`, or `production` are references that can point to different commits over time. When one job plans and another applies, the pipeline should pass the verified commit SHA and check out that exact SHA.

The workflow should ensure:

1. The pull request originates from a specific commit.
2. Checks and plans run on that commit.
3. After merge, the pipeline records the actual merged commit SHA.
4. The production plan is generated from the merged commit or designated release commit.
5. The apply job uses the exact same commit SHA and corresponding artifact, rather than fetching the latest content from a branch.

If a new commit is merged after a plan was created, the pipeline must not silently apply the old plan against a different code state. Generate a new plan, re-run policies, and request new approval if the changes affect prior decisions.

## 4. Pinning tool, provider, and module versions

Plan results can shift when Terraform, provider, or module versions change. Therefore, CI environments must use reproducible toolchains.

Example Terraform version constraint:

```hcl
terraform {
  required_version = ">= 1.8.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

The version constraints above illustrate a compatibility range rather than pinning a single version. `.terraform.lock.hcl` records resolved provider versions and checksums; this file generally needs to be committed so runs use identical provider selections. When upgrading providers, open a separate pull request, review schema changes, and inspect the plan before introducing it to production pipelines.

For external modules, pin registry versions or immutable Git refs. Avoid mutable Git branches as module sources for an approved release. When using container runners, pin image digests or controlled versions rather than mutable tags.

## 5. Managing parameters to prevent drift between plan and apply

Environment parameters may come from `*.tfvars`, `TF_VAR_*`, `-var` flags, CI variables, or secret managers. Pipelines must define which sources are authorized for each value and how precedence is handled when the same variable appears in multiple places.

An example structure:

```text
infra/
  modules/
  environments/
    dev/
      terraform.tfvars
    staging/
      terraform.tfvars
    production/
      terraform.tfvars
```

Non-secret variable files can be versioned in Git for review alongside code. Sensitive values should come from a secret manager or protected CI/CD variable mechanism; never commit secrets into variable files.

Required controls:

- Explicitly target the right root module and variable file for the target environment.
- Prevent runners from reusing variables or temporary files from prior jobs.
- Record the sources of critical variables and selected non-sensitive values.
- Do not let the apply job inject extra `-var` arguments outside the reviewed parameter set.
- If parameters change, generate a new plan and re-evaluate.
- Never print secret values, tokens, or private keys to logs to prove inputs.

For critical parameters such as account, region, CIDR, public access, instance size, and backup retention, use validations and policies to catch out-of-policy values.

## 6. Using saved plans to bind review to apply

Terraform supports saving a plan with `-out` and applying that file directly. This is the standard way to ensure the apply job executes the exact reviewed plan.

Example:

```bash
# Plan job
terraform init -input=false
terraform validate
terraform plan \
  -input=false \
  -var-file="environments/production/terraform.tfvars" \
  -out="tfplan"

# Apply job after approval
terraform apply -input=false "tfplan"
```

The apply job must use the exact binary plan that was generated and approved. Do not run `terraform apply` without a plan file if the goal is to apply the exact reviewed content; doing so computes and executes a new plan based on runtime state and inputs.

A saved plan is bound to the state and inputs at creation time. If state has changed, the plan may be rejected as stale. When that happens, generate a new plan, re-run policies, and review again. Do not try to bypass stale checks or force an outdated plan.

Saved plans may contain sensitive data. Store them in an access-controlled, encrypted artifact store with short retention; do not attach plans to public pull requests or dump full contents into logs.

## 7. Binding approval to the exact plan and environment

Approvals must clarify what the approver inspected. A generic "approved" status on a pipeline may be insufficient if plans, parameters, or environments can change afterward.

Approval evidence should link to:

- Commit SHA and repository.
- Environment, account/project, and root module.
- Plan artifact ID or hash.
- Parameter set or environment configuration version.
- Policy bundle/version and policy check results.
- Approver, timestamp, and justification if needed.

If a plan is regenerated, the artifact hash changes, or key inputs change, prior approvals no longer apply automatically. The pipeline must require re-review according to policy.

For production, use protected environments or equivalent approval mechanisms. Change authors should not self-approve sensitive changes when regulations or policies require separation of duties.

## 8. Verifying artifact provenance and integrity

Pipeline artifacts include saved plans, module packages, images, policy reports, and test evidence. Each artifact should have an immutable identifier and provenance metadata.

Helpful safeguards:

- Compute checksums or hashes for plans and critical artifacts.
- Bind artifacts to commit SHA, pipeline run ID, and environment.
- Store artifacts in repositories with read/write access controls and audit logging.
- Restrict who can overwrite artifacts after review.
- Use signatures or provenance attestations when supported by the platform.
- Apply only the verified artifact; never fetch a file with the same name from an untrusted source.
- Retain logs of toolchain, module, and policy versions used.

Checksums detect whether an artifact differs from a recorded digest, but are only effective when the checksum source itself is trustworthy. If the same account or job can overwrite both the artifact and checksum post-approval, add separated permissions, cryptographic signing, or immutable artifact storage.

## 9. Separating permissions across CI/CD jobs

Pipelines typically span multiple stages with distinct permission requirements:

| Job | Responsibility | Recommended permissions |
|---|---|---|
| Validate/test | Format, validate, lint, unit tests | Repository read; no production cloud permissions |
| Plan | Read state and resources, generate saved plan | Required provider read access and backend lock/read; no apply permissions where separable |
| Policy | Analyze plan and enforce guardrails | Read protected plan artifact; no infrastructure modification access |
| Approval | Review plan and authorize changes | View evidence and record decisions; no cloud credentials |
| Apply | Execute approved saved plan | Write access to target resources/environment and required backend |
| Verify | Check outputs, health, and system behavior | Prefer read access; grant write access only if tests require it and include cleanup |

A plan job may need backend state read and lock create/delete permissions; this does not mean it needs resource modification permissions. The apply job needs write permissions, scoped strictly to its assigned domain. Separating roles reduces the chance that an untrusted pull request can directly modify production.

Prefer OIDC federation or workload identity to issue short-lived credentials. Trust policies should restrict repository, branch/tag, audience, and protected environment. Never grant production credentials to pipelines from forks or untrusted branches.

## 10. Example controlled deployment pipeline

A reference workflow:

```mermaid
flowchart TD
    A[Commit / Pull request] --> B[Checkout commit SHA]
    B --> C[Format, validate, test]
    C --> D[Plan with pinned toolchain and parameters]
    D --> E[Policy check on saved plan]
    E --> F[Review exact plan artifact]
    F --> G{Approved?}
    G -->|No| H[Request revisions]
    G -->|Yes| I[Verify artifact, commit, and environment]
    I --> J[Apply exact saved plan]
    J --> K[Post-apply verification]
    K --> L[Store results and provenance]
```

A pipeline should follow these steps:

1. Check out the exact commit and verify repository/ref.
2. Install exact versions of Terraform/OpenTofu, providers, and modules.
3. Load exact environment parameters; verify backend, account, and region.
4. Run appropriate format, validate, test, and policy checks.
5. Generate the saved plan and store the artifact securely.
6. Review the plan, policy findings, and resource scope.
7. Bind approval to the plan hash, commit, and environment.
8. Apply the exact saved plan using an appropriately scoped identity.
9. Verify outputs, resource states, and system behavior.
10. Store evidence and deployment state.

## 11. Example pre-apply consistency check

An apply job can verify artifact metadata before invoking Terraform. The shell snippet below illustrates the logic only; how metadata and hashes are retrieved depends on the CI provider:

```bash
set -euo pipefail

# These values come from protected artifact metadata.
test "$(git rev-parse HEAD)" = "$APPROVED_COMMIT_SHA"
test "$DEPLOY_ENVIRONMENT" = "production"
test "$(sha256sum tfplan | cut -d ' ' -f 1)" = "$APPROVED_PLAN_SHA256"

# Apply the exact reviewed saved plan.
terraform apply -input=false tfplan
```

This example assumes metadata variables come from a trusted source and the job checked out the exact commit. If users can set `APPROVED_PLAN_SHA256` themselves or replace both the plan and metadata, the comparison provides no trust boundary. In real systems, approval metadata should be protected by the CI platform or an artifact/provenance system independent of the job fetching the artifact.

Do not place secrets in variables printed to logs. Verification commands should output only booleans or non-sensitive identifiers.

## 12. Handling changes to inputs or artifacts

During deployment workflows, several situations may arise:

| Detected change | Appropriate action |
|---|---|
| New commit pushed after plan generation | Check out new commit, regenerate plan, and re-review |
| Module/provider version changed | Re-initialize, regenerate plan, and re-run policies/tests |
| Variable file or env vars changed | Identify override source, regenerate plan, and require re-approval if affected |
| State modified by another apply | Do not use stale plan; generate a new plan |
| Plan hash does not match approval record | Halt apply and investigate artifact/provenance |
| Wrong backend, workspace, or account | Stop immediately before calling providers; verify target environment |
| Policy bundle changed after review | Re-run policies on the plan and re-evaluate decision |
| Secret version changed | Assess impact; if secret is a plan/resource input, regenerate plan and re-review |

Do not proceed simply because the artifact filename is still `tfplan` or the pull request status still reads approved. Filenames and generic status flags do not prove the artifact still matches what was approved.

## 13. Post-apply verification and storing evidence

A successful apply only confirms the tool completed operations per the plan. The pipeline should verify:

- Do outputs match expected resource IDs/endpoints and the right environment?
- Does the provider report resources in the desired state?
- Are DNS, TLS, networking, and IAM operating as designed?
- Do health/readiness checks and smoke tests pass?
- Do metrics, logs, and alerts show system stability?
- Is there any unexpected drift immediately after apply?

Deployment evidence should link commit SHA, plan hash, module/provider versions, parameter set ID, policy results, approval identity, pipeline run ID, and verification results. Never embed state, saved plans, or secrets in unprotected reports.

## 14. Common mistakes in IaC CI/CD integration

| Mistake | Consequence | Control |
|---|---|---|
| Plan on commit A, apply from latest branch | Applies unreviewed content | Check out and verify exact commit SHA |
| Re-planning in the apply job | Executed actions differ from approved plan | Apply the reviewed saved plan |
| Apply job uses a different variable file | Unexpected configuration changes | Pin parameter sets and verify override sources |
| Using unpinned modules/providers | Plan outputs can shift between runs | Pin versions and commit lock file |
| Approval bound only to pipeline, not plan | Artifact could change after approval | Bind approval to plan hash and metadata |
| Overwritable artifacts | Applying unintended content | Controlled artifact store, checksums/signatures |
| Plan job holds apply permissions | Untrusted PRs could alter infrastructure | Separate plan and apply permissions |
| Shared credentials across all environments | Dev incident can affect production | Separate roles and short-lived credentials |
| Ignoring stale plans or policy failures | Executing an invalid plan | Stop, regenerate plan, and re-review |
| Skipping post-apply verification | Infrastructure provisioned, service broken | Post-apply tests and observability |

## 15. Pre-enablement checklist for apply pipelines

- [ ] Commit SHA is captured and preserved from plan through apply.
- [ ] Terraform/OpenTofu, providers, modules, and runner images are version-pinned.
- [ ] Environment parameter sets are defined, reviewed, and protected.
- [ ] Backend, workspace, account/project, and region are verified in both plan and apply.
- [ ] Saved plans are stored in a controlled artifact store with IDs/hashes.
- [ ] Policy checks run against the exact saved plan to be applied.
- [ ] Approvals bind to commit, plan hash, environment, and policy results.
- [ ] Input or state changes invalidate plans/approvals per defined rules.
- [ ] Plan, policy, approval, apply, and verify jobs have separated, appropriate permissions.
- [ ] Short-lived credentials and CI trust policies are scoped by repository/ref/environment.
- [ ] Apply job verifies the artifact prior to execution and uses the exact saved plan.
- [ ] Post-apply verification and secret-free provenance/evidence storage are enabled.

CI/CD delivers reliable IaC workflows only when approval decisions bind to exactly what runs. Preserving the commit, tool versions, parameter sets, backend, and saved plan prevents pipelines from accidentally executing a different change. Combining artifact identifiers, scoped approvals, least privilege, and post-apply verification makes every deployment verifiable from source code to final infrastructure state.
