# Detecting Newer Configurations and Handling Stale Check Results

In an Infrastructure as Code (IaC) CI/CD workflow, a check returning success once is not enough to authorize deployment. While a pipeline runs, a pull request can receive new commits, the base branch can advance, modules or policies can be updated, and another pipeline can modify state or target infrastructure. When that happens, older check results no longer prove the current configuration is safe to apply.

Check results are valid only for the exact code revision, inputs, tools, policies, and environment they evaluated. If any critical factor changes, the pipeline must identify which results are stale, re-run required steps, and permit apply only when fresh evidence binds to the exact configuration being approved.

## 1. Why can CI/CD results become stale?

Pipelines usually run asynchronously. A job can take several minutes or longer to download dependencies, validate, test, generate a Terraform plan, and wait for reviewers. During that interval, repository or infrastructure state can change.

Example:

1. A pull request at commit `A` starts formatting, tests, policy checks, and a Terraform plan.
2. The jobs finish and report success.
3. An engineer pushes commit `B` to the same pull request, modifying a security group and changing a module.
4. Green checks from commit `A` still show in the UI or old artifacts remain stored.
5. If the workflow only checks whether the pull request has ever had a passing run, commit `B` could be merged or applied without being tested.

This is an evidence freshness failure. It can happen to tests, policy scans, plans, approvals, security scans, and drift check results.

## 2. Identifying the exact configuration that was checked

Never identify a configuration solely by branch name such as `main`, `develop`, or `feature/network`. Branch names are mutable pointers; a commit SHA identifies exact code contents.

An IaC run should record minimal metadata:

| Component | Identifying information | Why it matters |
|---|---|---|
| Source code | Repository, commit SHA, tree, or source revision | Pinpoints the exact content checked |
| Pull request | ID, head SHA, base SHA, or merge commit | Identifies the change and comparison baseline |
| Dependencies | Module version/ref, provider lockfile, dependency checksums | Dependency changes can alter results |
| Toolchain | Terraform CLI, runner/container image, test tool versions | Results can differ across tool versions |
| Policy | Policy bundle version and rule set | Evaluation rules can be updated independently |
| Inputs | Environment, workspace, region, non-sensitive vars, or input fingerprint | Same code with different values can produce a different plan |
| Deployment target | Account/project, root module, backend/state reference | Prevents cross-environment result mix-ups |
| Run | Pipeline run ID, job ID, timestamp, and actor | Links logs, artifacts, and approvals |

Do not record secret values in manifests to identify inputs. You can store configuration versions or appropriately generated fingerprints, but avoid generating guessable fingerprints for low-entropy secrets. Usually, recording the secret source name, secret version, or protected reference ID is sufficient.

## 3. Detecting newer commits

When a job starts, the pipeline must record the commit it is checking. Before marking results valid or advancing to the next step, the pipeline compares that revision against the current revision of the pull request or deployment branch.

Basic rules:

- If the checked SHA equals the current pull request SHA, results remain eligible for consideration, provided other inputs and the environment also have not changed.
- If the current SHA differs from the checked SHA, the previous run is stale for the new configuration.
- If the base branch changes and the workflow requires evaluating the new merge result, regenerate the merge commit or re-run checks per platform mechanics.
- If the pull request is closed, superseded, or moved out of a deployable state, stop using old artifacts.

Example commit check in a shell job:

```bash
CHECKED_SHA="${CHECKED_SHA:?missing checked revision}"
CURRENT_SHA="$(git rev-parse HEAD)"

if [ "$CHECKED_SHA" != "$CURRENT_SHA" ]; then
  echo "Source revision changed; checks are stale."
  exit 20
fi
```

This example simply compares the current checkout against the revision the job was asked to check. In real CI, `CHECKED_SHA` must come from the initial run's event or manifest; never overwrite it with the new SHA right before comparison, as that hides revision drift.

For pull requests, clarify whether the pipeline tests the head commit or a temporary merge commit. If policy requires verifying mergeability against the current base, results on an older head commit may be insufficient. When the base branch receives new changes, the merge result can change even if the pull request has no new commits.

## 4. Binding checks to the right revision in review rules

Branch protection or merge rules should require status checks to apply to the current commit. Never accept a passing status from an earlier commit solely because the check name or pull request matches.

Helpful controls:

- Require checks to run on the latest revision before merging.
- When the head or merge result changes, re-run required checks or mark them pending/stale.
- Permit merge only when required checks on the exact revision succeed.
- Use a merge queue or merge-result verification if multiple pull requests can update the base branch concurrently.
- Cancel or mark old jobs obsolete on new pushes where supported by the CI platform.
- Ensure apply jobs do not rely on check results tied only to a pull request ID without a commit SHA.

A green checkmark in the UI is insufficient evidence unless you know which commit produced it. Systems must store the revision and run ID alongside status.

## 5. Tests, scans, and policy results can go stale too

Terraform plans are not the only outputs that expire. Every check result binds to a specific set of inputs.

| Result | Can become stale when | Typical required action |
|---|---|---|
| Format and validate | Source code or CLI version changes | Re-run on the new revision |
| Unit/module tests | Code, fixtures, modules, or dependencies change | Re-run affected tests or the full required suite |
| Security scan | Code, dependencies, scanner database, or rule set changes | Re-scan per updated policy |
| Policy check | Plan, policy bundle, or evaluation inputs change | Re-evaluate exact plan and policy version |
| Terraform plan | Code, variables, modules, providers, state, or target changes | Generate a new plan and re-review |
| Approval | Plan, commit, environment, or blast radius changes | Request re-approval |
| Drift check | Infrastructure or state changes after the read | Refresh/re-plan before deciding to apply |

Caching can speed up pipelines, but caches must never sever the link between results and inputs. If you cannot prove the cache key covers every factor affecting the result, re-run the check instead of reusing uncertain results.

## 6. Detecting stale Terraform plans

A Terraform plan is computed from configuration, state, and provider data at plan time. When saving a plan for review and later apply, generate a saved plan:

```bash
terraform plan -out=change.tfplan
terraform show change.tfplan
```

A saved plan must be bound to the commit SHA, environment, root module, workspace, state scope, Terraform/provider versions, and input set used. Never reuse a dev plan for staging or production just because source code matches.

Terraform validates saved plans against state. If state was updated after the plan was generated, Terraform usually refuses to apply the saved plan because it is stale. This is a critical safeguard against applying a plan built on an outdated state snapshot.

However, distinguish state changes from direct infrastructure changes:

- If another apply updates the same state, the old saved plan is typically detected as stale and cannot be applied.
- If a resource is modified directly in the cloud while state has not been updated, a saved plan will not necessarily detect drift introduced after plan creation.
- If newer configuration, variables, modules, or policies are pushed after plan creation, the old plan still represents the old revision and cannot prove the new revision was checked.

Therefore, in addition to Terraform's built-in stale check, pipelines must verify revision and deployment context. For high-risk changes or plans that waited a long time, run a fresh refresh/plan to assess current target state.

## 7. When must a new plan be generated?

Terraform itself does not enforce a single fixed expiration timer across all saved plans. Organizations must define a freshness policy matching risk level, approval wait times, and rate of infrastructure change.

Generate a new plan whenever any of these occur:

1. The commit or merge result changes.
2. Variable files, non-sensitive environment variables, or configuration sources change.
3. Modules, providers, lockfile, Terraform CLI, or runner image change.
4. The policy bundle or compliance requirements change.
5. State is updated by another run.
6. Signs indicate target infrastructure changed after the last refresh.
7. The plan exceeds the organization's freshness TTL.
8. Environment, account, region, workspace, or backend no longer matches the manifest.
9. The plan artifact lacks metadata, fails checksum verification, or lacks verifiable provenance.

New plans must be generated in the exact context, stored as new artifacts, and re-reviewed. Never edit an old plan or alter metadata to make it appear generated from a newer revision.

## 8. Binding approvals to the exact plan

Approval is meaningful only if reviewers know exactly which changes were authorized. If the plan changes after approval, the previous decision does not automatically carry over to the new plan.

An approval record should link to:

- Commit SHA and pull request or change request.
- Plan artifact ID and checksum.
- Environment, account/project, and state scope.
- Summary of resources created, updated, replaced, and destroyed.
- Policy bundle version and required check results.
- Approver, timestamp, and decision.

If a new commit, new plan, or material scope change occurs, require re-review. Some organizations may allow automated re-approval for changes proven not to alter scope, but such rules must be explicitly defined and evidenced; never guess based on only a few lines of code changing.

## 9. Avoiding race conditions between plan and apply

A race condition occurs when two pipelines deploy to the same state or when the environment changes between planning and applying.

Example:

1. Pipeline A generates a plan against the current state serial.
2. Pipeline B applies another change and updates state.
3. Pipeline A attempts to apply its old saved plan.
4. Terraform detects that state changed and typically rejects the old plan.

This is why state locking and concurrency controls are essential. However, state locks typically protect active state reads/writes within a single command; they do not hold a lock across the entire time waiting for reviewers between plan and apply.

Safeguards:

- Use concurrency groups keyed by state scope or environment to serialize apply jobs.
- Enable backend state locking.
- Before apply, verify commit, plan artifact, checksum, approval, and target still match.
- If state changed or Terraform reports a stale saved plan, generate a new plan and re-review.
- If out-of-band changes occurred, run a new refresh/plan to surface drift before applying.
- Minimize time between plan, approval, and apply; enforce artifact TTLs per policy.

Never force-unlock or bypass stale plan errors to force a deployment. Those errors may be protecting state and infrastructure from inconsistent concurrent runs.

## 10. How does a pipeline handle stale results?

A high-level workflow can be structured as follows:

```mermaid
flowchart TD
    A[Receive commit or pull request event] --> B[Record revision and context fingerprint]
    B --> C[Format, validate, test, scan, and policy]
    C --> D[Generate Terraform plan]
    D --> E[Save plan and manifest with checksum]
    E --> F[Review and approval]
    F --> G{Revision and context still current?}
    G -->|No| H[Mark stale, cancel apply]
    H --> I[Re-run checks and generate new plan]
    I --> E
    G -->|Yes| J{Plan, approval, and target match?}
    J -->|No| H
    J -->|Yes| K[Apply exact saved plan]
    K --> L[Post-deployment verification]
```

The freshness check must sit right before apply, since commits or state can change while waiting for approval. If a pipeline checks the revision at the start of the apply job and then waits again or executes dependencies, ensure the final verification occurs close enough to apply.

## 11. Example manifest for a check run

A structured manifest helps pipelines and reviewers trace where results originated. The example below is illustrative data:

```yaml
run_id: "iac-prod-2026-12-02-0081"
source:
  repository: "platform/infrastructure"
  commit_sha: "0123456789abcdef0123456789abcdef01234567"
  pull_request: 581
  base_sha: "abcdef0123456789abcdef0123456789abcdef01"
target:
  environment: "production"
  root_module: "environments/production"
  state_reference: "production/application"
toolchain:
  terraform_version: "1.9.8"
  lockfile_sha256: "example-lockfile-digest"
  policy_bundle_version: "2026.12.1"
plan:
  artifact: "restricted://plans/run-0081/change.tfplan"
  sha256: "example-plan-digest"
  created_at: "2026-12-02T08:20:00Z"
approval:
  plan_sha256: "example-plan-digest"
  approved_by: "release-reviewer"
  approved_at: "2026-12-02T08:31:00Z"
```

In real systems, Terraform version, checksums, and timestamps must come directly from the run. Never store credentials or sensitive variable values in manifests. `state_reference` should be a protected identifier without tokens or authenticated URLs.

Prior to apply, the pipeline validates the manifest against current state:

- Commit SHA is still the approved revision.
- Base/merge result still satisfies review requirements.
- Plan artifact exists and checksum matches.
- Approval references the exact plan checksum and target.
- Toolchain, policy, and input versions have not changed outside the evaluated scope.
- State has not been updated in a way that invalidates the plan.

## 12. Distinguishing result states

Do not collapse every outcome into pass/fail. Pipelines should distinguish:

| State | Meaning | Action |
|---|---|---|
| Passed and current | Checks succeeded on the current revision and context | Eligible to proceed if other gates pass |
| Passed but stale | Checks previously passed, but revision or inputs changed | Do not merge/apply; re-run required steps |
| Failed | A check found an error or violation | Fix root cause and re-run |
| Canceled/superseded | Job was canceled or replaced by a newer run | Never treat as pass; use latest run |
| Incomplete/unknown | Infrastructure failure, missing permissions, timeout, or missing artifact | Investigate and re-run; never infer a pass |
| Approval expired | Approval exceeded TTL or plan/context changed | Request re-approval |

Specifically, `canceled`, `skipped`, `timed out`, or `not run` are not equivalent to `passed`. If a required step did not complete, the pipeline must block merge or apply per policy.

## 13. Caching and reusing check results

Caching can shorten CI times, but is safe only when the cache key covers all factors affecting the result. A cache key based solely on branch name or directory name is insufficient when source code, dependencies, or policies can change.

For IaC, caching or result reuse must account for:

- Commit or hash of relevant configuration files.
- Provider lockfile and module versions.
- Terraform version and runner image.
- Non-sensitive variable files and environment parameters.
- Policy version, scanner database, or test fixtures.
- Target environment and state scope.

Never cache state as an ordinary artifact shared across jobs. State must be retrieved from a backend with locking and access controls. Likewise, never reuse a saved plan merely on a cache hit; plans need independent freshness and context verification.

If constructing a complete cache key is difficult, prefer re-running required checks. The cost of one extra run is typically far lower than the risk of deploying infrastructure based on stale evidence.

## 14. Handling changes during active deployment

New commits may arrive while an older pipeline is applying. How to respond depends on the stage:

- **Before plan:** cancel the old run or let checks finish while marking it superseded; start a new run on the current revision.
- **After plan, before approval:** mark the old plan stale and generate a new plan.
- **After approval, before apply:** re-verify revision, plan digest, and target; if anything changed, require a new plan and approval.
- **During apply:** never abruptly kill the process just because a new commit arrived. Determine which API operations were sent and resource status; let the job finish or cancel via a safe procedure, then generate a new plan on the current state.
- **After apply:** the new commit requires its own check and plan cycle; never use prior results to certify a new commit.

Canceling a job while a provider is creating or updating resources can leave asynchronous operations in flight. After cancellation or timeout, inspect state and the target system before proceeding.

## 15. Practical scenario

A pull request modifies a production database configuration. The pipeline runs on commit `A`, checks policies, generates a plan, and requests approval. A reviewer confirms the plan leaves subnets unchanged and only increases storage capacity.

While awaiting approval, an engineer pushes commit `B` to modify a security group and enable an additional backup parameter. Policy and plan results for commit `A` still display as passing. Without revision verification, the reviewer could accidentally approve the new change based on the old plan.

A proper workflow detects that the current head SHA is `B`, differing from SHA `A` in the manifest. The pipeline marks the old run superseded, blocks applying the old artifact, and re-runs formatting, tests, policies, and planning on `B`. The reviewer inspects the new plan, verifies the security group and backup changes, and approves that exact plan checksum. Before apply, the pipeline performs a final check on revision and target; if state changed in the meantime, Terraform rejects the stale saved plan and the team generates a fresh plan.

By linking commit, plan, approval, and state scope, the team can prove exactly what was checked and approved.

## 16. Common mistakes

- **Checking only whether the pull request is green:** fails to verify checks belong to the latest commit.
- **Using branch names instead of commit SHAs:** branches can point to different revisions after a job starts.
- **Applying an old plan after code changes:** the plan represents an earlier configuration.
- **Reusing approvals for a new plan:** reviewers never inspected the new changes, yet the pipeline applies them.
- **Ignoring base branch or merge result changes:** results may no longer reflect what actually gets merged.
- **Sharing concurrency across unrelated states or leaving the same state unlocked:** causes collisions or needless blocking.
- **Force-unlocking on stale plan errors:** bypasses safety signals instead of checking why state changed.
- **Treating timeouts or cancellations as passes:** skips incomplete checks.
- **Trusting caches without context fingerprints:** reuses results produced from different inputs.
- **Failing to store metadata and artifact provenance:** cannot prove which commit, toolchain, and policy produced a plan.

## 17. Pre-merge and pre-apply checklist

Before merging or applying IaC, confirm:

1. Required checks belong to the current commit SHA and merge result.
2. No newer commit or newer run supersedes the reviewed results.
3. Tests, security scans, and policies ran with defined tool, dependency, and rule set versions.
4. The plan was generated from the exact root module, workspace, backend, account, and environment.
5. The plan artifact exists, matches its checksum, and has verified provenance.
6. Approvals bind to the exact commit, plan digest, and change scope.
7. The plan has not exceeded the organization's freshness window.
8. State has not been updated by another apply; backend locking and concurrency are configured.
9. Drift checks are run where infrastructure may change outside IaC.
10. The apply job executes the exact approved saved plan and stores outcome evidence.
11. If any condition cannot be verified, the pipeline halts and requires re-checking.

## 18. Key takeaways

- CI/CD results are valid only for the exact revision, inputs, toolchain, policy, and environment evaluated.
- Commit SHAs identify source code accurately; branch names do not prove freshness.
- When the head SHA or merge result changes, stale checks must be marked invalid or re-run.
- Terraform saved plans bind to a state snapshot; state changes can cause apply to reject old plans.
- Out-of-band drift can occur after planning without state changing; refresh/re-plan when context shifts.
- Approvals must bind to the exact commit and plan artifact/checksum; new plans require re-review.
- State locking protects concurrent state operations but does not lock across approval wait times.
- Use state-scoped concurrency controls, verify freshness immediately before apply, and set artifact TTLs per policy.
- Canceled, skipped, timed out, or incomplete are never passing states.
- Caches are safe only when keys cover every input affecting the output.

Reliable CI/CD checks not only whether a job once succeeded, but whether that result remains valid for the configuration being deployed. When revisions, plans, approvals, state, and environments are linked via clear metadata, pipelines catch stale evidence, re-run the right steps, and prevent new changes from shipping on old validation results.
