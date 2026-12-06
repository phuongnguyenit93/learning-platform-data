# Managing Configuration Changes via Commits and Review Requests

Infrastructure as Code (IaC) can create, replace, or delete resources currently serving production systems. A small change in network configuration can break connectivity; a permission change can broaden access scope; a module update can impact multiple environments. Therefore, every IaC change needs a clear history, pre-apply validation, and someone responsible for reviewing its impact.

**Managing IaC changes via commits and review requests is the workflow of recording each change in a version control system, proposing changes via a dedicated branch, running automated checks, and requiring responsible reviewers to evaluate them before merging or deploying.** Git provides history and comparison capabilities; commits record a unit of change; pull requests or merge requests gather the diff, rationale, plan, and check results for others to review.

This workflow turns infrastructure configuration into a reviewable part of the software lifecycle. It helps the team know what will change, why it needs to change, who proposed it, who approved it, and which deployment applied that change. However, merging a commit does not automatically prove infrastructure was deployed successfully; the apply and verification process still needs separate management.

## Why Must IaC Changes Be Managed Through Git?

When configurations are edited directly on personal machines or management consoles, teams struggle to determine which version reflects the desired state. Unrecorded operations can create configuration drift, causing subsequent runs to behave differently from expectations. Without a change history, finding root causes during incidents also takes far longer.

Putting IaC code in Git brings these capabilities:

- **Traceable history:** commits record the author, timestamp, content, and message describing the change. Teams can review or compare against prior versions.
- **Scoped changes:** separate branches isolate work in progress from the stable version on the main branch.
- **Pre-merge review:** pull requests/merge requests allow others to read diffs, ask about design decisions, and assess impact.
- **Automated checks:** CI can run format, validate, lint, policy checks, module unit tests, and generate Terraform plans to assist reviews.
- **Accountability assignment:** CODEOWNERS, required reviewers, and branch protection rules define who must inspect sensitive configuration areas.
- **Reproducibility:** pipelines can pull the exact merged commit to generate plans and deploy, linking source code to infrastructure change runs.
- **Auditing:** commit history, reviews, approvals, and deployment logs support incident investigation and demonstrate control processes.

Git does not automatically guarantee configuration quality. A commit can still contain bugs, and an approved pull request can still cause dangerous changes if plans go unchecked or deployment permissions are overly broad. The workflow's value comes from combining code history with testing, expert review, and controls during apply.

## Objects to Distinguish

| Object | Meaning in the IaC Workflow |
|---|---|
| Working tree | Changes currently in the working directory not yet recorded in a commit |
| Commit | A snapshot of repository content at a point in time, with an identifier and descriptive message |
| Branch | A pointer to a sequence of commits, typically used to develop an independent change |
| Diff | The difference between two versions, showing which lines were added, modified, or deleted |
| Pull request / Merge request | A request to merge changes from a source branch into a target branch, accompanied by discussion and check results |
| Reviewer | A person evaluating the correctness, impact, and appropriateness of a change |
| CI check | An automated task verifying code, dependencies, policies, or change plans |
| Approval | Acceptance under repository or organizational rules; does not necessarily equate to apply |
| Deployment record | Evidence showing which commit or plan was applied, in which environment, and by which identity |

A change typically starts in the working tree, gets split into one or more commits, and is then proposed via a pull request. Once checks and approvals pass, the change is merged into the target branch. Deployment pipelines can generate a plan from the merged commit, require environment approval, and then apply. Each step serves a distinct purpose and produces distinct evidence.

## Change Workflow from Branch to Infrastructure

A reference workflow:

```mermaid
flowchart TD
    A[Stable branch] --> B[Create working branch]
    B --> C[Edit IaC code and create commits]
    C --> D[Open pull request]
    D --> E[CI: format, validate, test, and policies]
    E --> F[Generate plan and attach safe results]
    F --> G[Reviewers evaluate diff and plan]
    G --> H{Ready to merge?}
    H -- Not yet --> I[Respond and update commits]
    I --> E
    H -- Passed --> J[Merge into stable branch]
    J --> K[Generate plan for target environment]
    K --> L[Deployment approval]
    L --> M[Apply exact approved plan]
    M --> N[Post-deployment check and save audit]
```

Steps can be structured differently depending on the Git and CI/CD platform, while preserving the link between commit, plan, approval, and apply run.

1. **Create a branch:** start from an updated version of the main branch. Name the branch to express purpose or work item ID.
2. **Make changes:** modify necessary code, variables, modules, or policies. Keep change scope focused and keep secrets out of the repository.
3. **Local checks:** format, validate, check dependencies, and generate a plan if the development environment allows.
4. **Commit:** record meaningful units of change with clear messages.
5. **Open a pull request:** describe rationale, scope, impact, testing methods, and areas needing reviewer attention.
6. **CI and review:** run automated checks, generate plans, and request appropriate reviewers to evaluate both code and impact.
7. **Merge:** merge only when mandatory conditions pass and the change is approved.
8. **Deploy:** generate or confirm the plan for the exact environment, approve per risk level, and then apply.
9. **Verify:** check resources and services, record results, and link the deployment run to the applied commit.

For emergency changes, organizations can use an expedited workflow while still recording who acted, why, scope, and subsequent code updates. Do not allow emergency changes to become long-lived out-of-band configurations outside Git with no owner.

## Designing Reviewable Commits

A commit is Git's basic unit of history. A good commit helps readers understand what purpose a change serves and where its boundaries lie. With IaC, commits should focus on one reviewable intent, such as adding a subnet, updating a role policy, or bumping a module version.

### Keep Commits Small and Purposeful

A massive commit might simultaneously change networking, IAM, images, modules, and configurations across multiple environments. When that happens, reviewers struggle to identify which change introduces risk, and partial recovery becomes complex.

Do:

- Group tightly related changes into the same commit.
- Separate bulk formatting changes from behavioral changes when possible.
- Separate provider/module upgrades from business resource changes if doing so makes reviews clearer.
- Keep auto-generated files, logs, state, or cache directories out of commits unless the repository has a specific reason.
- Avoid mixing unrelated bug fixes into the same commit just because they sit in the same working tree.

Not every commit needs to touch exactly one file or one resource. The criterion is whether a reviewer can explain the commit's purpose and fully evaluate its impact.

### Write Meaningful Commit Messages

Messages should answer what this change does and why. A short structure with a summary line and supplementary body can be used.

Example:

```text
feat(network): add private subnet for application workers

Create a dedicated subnet in the application VPC and associate it
with the private route table. This isolates worker nodes from the
public ingress tier.
```

Common conventions:

- Use verbs describing the outcome: `add`, `restrict`, `update`, `remove`, `pin`, `split`.
- State the affected component or scope: `network`, `iam`, `state`, `module`, `production`.
- Explain the rationale or related requirement in the body when changes have major impact.
- Link ticket or incident IDs if the organization uses an issue tracker.
- Do not include sensitive information, tokens, or customer data in commit messages.

Conventions such as Conventional Commits can help automatically categorize changes and generate changelogs, provided the team agrees on one standard and applies it consistently.

### Inspect Content Before Committing

Basic Git commands:

```bash
git status --short
git diff
git diff --check
git diff --staged
git add modules/network/main.tf
git diff --staged
git commit -m "feat(network): add private application subnet"
```

`git status` shows which files changed; `git diff` inspects unstaged changes; `git diff --staged` inspects the exact content about to be committed. `git diff --check` detects certain whitespace issues. Before committing, verify no unintended state, plans, credentials, or temporary files are included.

If a single file contains both related and unrelated changes, partial staging via `git add -p` can be used. However, do not create commits missing necessary dependencies just to keep commits small; completeness of the change still matters.

## Branches and Isolating Work

Branches let developers make changes without directly affecting the stable branch. A simple workflow uses short-lived branches per task and merges promptly after review.

Example:

```bash
git switch main
git pull --ff-only
git switch -c feat/private-app-subnet

# Edit configuration and verify
git status --short
git add modules/network
git commit -m "feat(network): add private application subnet"
git push -u origin feat/private-app-subnet
```

Branch names should be easy to find and reflect scope, such as `feat/`, `fix/`, `chore/`, or a ticket ID. Long-lived branches easily diverge from main, accumulate conflicts, and cause plans to be generated from stale states.

When updating a branch from main, pay attention to state and the target environment. A plan generated before a merge or before dependency updates may no longer reflect the final configuration. CI should regenerate plans when commits or relevant inputs change.

For teams working concurrently on the same state, branches isolate source code but do not automatically isolate state. Two pull requests can generate plans against the same state and propose conflicting changes. Coordinate plan/apply per state or environment, use backend locking when supported, and regenerate plans after a prior change has been applied.

## Pull Requests as Change Review Records

A pull request (PR) or merge request (MR) gathers diffs, messages, discussions, and check results before changes are merged. For IaC, a PR should help reviewers answer four questions:

1. **Why change?** What business requirement, incident, security improvement, or operational goal drives this change?
2. **What changes?** Which resources, attributes, modules, environments, and dependencies are affected?
3. **What is the impact?** Will the plan create, update, replace, or destroy any resources? Are there outages, permission changes, or data impacts?
4. **How was it verified?** Which automated checks, tests, plans, approvals, and recovery plans have been executed?

### What Should Be Included in a PR Description

A quality PR description typically includes:

- **Goal:** the problem or requirement the change addresses.
- **Scope:** affected modules, resources, accounts/projects, regions, and environments.
- **Design:** key decisions and rationale for choosing the implementation approach.
- **Checks:** commands or jobs run, results, and check limitations.
- **Plan:** summary counts of resources added, updated, replaced, or destroyed; links to protected artifacts if needed.
- **Risks:** outages, permission changes, routing changes, cost, data, or compatibility.
- **Deployment and recovery:** apply ordering, approval conditions, verification steps, and fallback plans if failure occurs.

There is no need to paste entire CI logs into the description. Link to check results and summarize what reviewers need to know to make a decision.

### Example PR Description

```markdown
## Goal
Isolate application workers from the public subnet to reduce direct access surface.

## Changes
- Add a private subnet in the application VPC.
- Associate the subnet with the private route table.
- Update security groups to accept traffic only from the permitted application tier.

## Checks
- terraform fmt -check: PASS
- terraform validate: PASS
- Policy checks: PASS
- Terraform plan: 2 to add, 1 to change, 0 to destroy.

## Impact and Deployment
- New resources reside in the staging environment.
- Route and health check verification needed after apply.
- No changes to production state.

## Recovery
If connectivity checks fail, restore routes/security rules per the reviewed plan
and re-verify worker traffic flows.
```

The plan counts and steps in this example merely illustrate content structure; actual PRs must pull directly from the plan output and deployment design of that specific change.

## Reviewing IaC Code and Reviewing Terraform Plans

Code review and plan review are complementary activities. The diff shows which lines the author modified and the intent expressed in code. The plan shows how the tool expects to change real resources when comparing configuration with state and APIs.

### Reviewing the Diff

Reviewers should check:

- Whether resource, module, variable, and output names are clear.
- Whether the change targets the correct environment and account scope.
- Whether dependencies are expressed via explicit references.
- Whether there are dangerous defaults, wildcard permissions, or overly broad network rules.
- Whether there are unintended provider/module version or lock file changes.
- Whether secrets, state, plans, or auto-generated files are being added to the repository.
- Whether state address structures or module paths changed in a way requiring migration.
- Whether documentation, tests, and policies are updated alongside the change.

### Reviewing the Plan

With Terraform, plans typically display resources to be created, updated, replaced, or destroyed. Reviewers need to watch for:

- **Create:** do new resources have the right account, region, name, network, and permissions?
- **Update in-place:** which attributes change, and do they affect service availability or security?
- **Replace:** why must the resource be replaced? Do IP addresses, data, or connections need preservation?
- **Destroy:** which resources are deleted? Are there persistent data, DNS records, permissions, or dependent services?
- **Unknown values:** which values are only known at apply time, and do they affect the review decision?
- **Drift:** did the plan detect out-of-band changes that need investigation?
- **Scope:** did any resources outside the PR scope appear due to dependency or state changes?

A syntactically valid plan can still cause unintended impact. Reviewers must understand the goal and target environment, not just glance at total resource change counts.

### Keeping Plans Tied to the Reviewed Commit

CI can generate a plan artifact for a specific commit, storing it alongside the commit hash and environment metadata. Once reviewed, the deployment pipeline should apply the exact approved plan if it remains valid. If code, state, or inputs change such that the old plan is no longer usable, generate a new plan and re-review.

Plan files and `terraform show` output can contain sensitive information or infrastructure details. Do not expose plans in public logs or artifacts anyone can download. Use restricted access permissions, short retention periods, and appropriate artifact protection policies.

## CI Checks and Mandatory Conditions Before Merging

CI helps run checks repeatedly and consistently. A PR pipeline can include:

| Check | Purpose | Example |
|---|---|---|
| Format | Standardize formatting | `terraform fmt -check` |
| Validate | Check configuration structure | `terraform validate` after appropriate init |
| Lint | Detect errors and convention violations | TFLint or equivalent lint tool |
| Dependency | Verify locked providers/modules | Check lock file and module sources |
| Unit/module tests | Check module behavior and contracts | Terraform test or equivalent test harness |
| Security scan | Find risky configurations and exposed secrets | IaC scanner, secret scanning |
| Policy as code | Verify organizational rules | OPA/Conftest, Sentinel, or equivalent policy engine |
| Plan | Display projected impact | `terraform plan` for selected environments |

CI should use locked toolchain versions and least-privilege permissions. For pull requests from forks or untrusted sources, do not grant production credentials or state write permissions. Run static checks requiring no credentials first, then generate plans only with necessary read permissions inside a protected workflow.

Merge conditions typically include:

- All mandatory checks pass.
- Required number of reviewers have approved with no unresolved change requests.
- Owners of sensitive areas have approved.
- Branch is up to date per repository rules.
- No new unreviewed commits were pushed after the last review.
- Plans were generated from matching commits and inputs, with no unexpected actions.

Do not set conditions based solely on "green CI" status. A job might skip real environments, lack permissions to read full attributes, or fail to cover a certain resource type. Reviewers must know which checks ran and their limitations.

## Branch Protection, Reviewers, and Ownership

Branch protection or rulesets can require pull requests, mandatory reviews, status checks, valid commit history, and block force pushes or deletion of main branches. These rules ensure stable branches only receive changes that passed the workflow.

For IaC, define owners by areas of responsibility:

- Network team reviews VPC/VNet, subnets, routes, DNS, and firewalls.
- Security team reviews IAM, policies, keys, secret integrations, and trust relationships.
- Platform team reviews clusters, compute, storage, and platform modules.
- Service teams review application-owned resources and environment configuration variables.

A `CODEOWNERS` file can assign default reviewers per path. Example:

```text
modules/network/         @platform-network
modules/iam/             @security-engineering
environments/production/ @platform-operations
```

This syntax illustrates platforms supporting CODEOWNERS. Check exact rules of the Git platform in use, especially how team names, paths, and mandatory approvals are handled.

Reviewers need sufficient context and expertise to evaluate impact. One person clicking approve does not replace the resource owner's accountability. For high-risk changes, require approvals from two people or two independent teams.

## Approval, Merge, and Apply Are Distinct Milestones

In a controlled workflow, distinguish:

- **Review approval:** reviewers confirm the code change can be merged under repository rules.
- **Merge:** commits are integrated into the target branch, creating a new configuration version of the source of truth.
- **Deployment approval:** authorized personnel allow changes to impact a specific environment.
- **Apply:** the tool executes the change plan against infrastructure.
- **Post-deployment verification:** checking resource and service health after apply.

For staging, organizations may allow automatic apply after merge if risk is low and checks are thorough. For production, separate environment approval may be required. An approved PR does not automatically authorize deployment to every environment.

Pipelines should verify the exact commit, backend/state, account/project, region, and workspace before applying. The identity used to apply needs restricted permissions and should only be granted inside protected jobs. Deployment logs should record the commit, appropriate plan identifier or hash, environment, approver, execution identity, and outcome.

## Managing Secrets in Git and the Review Workflow

IaC code often references credentials, passwords, tokens, private keys, or service secrets. Do not commit these values to the repository, including in examples, `.tfvars` files, inventories, or PR descriptions.

Measures to enforce:

- Store secrets in a secret manager or organization-approved credential provisioning system.
- Use workload identities or short-lived credentials when the platform supports them.
- Pass secrets only to jobs that need them and restrict read access by environment.
- Enable secret scanning on the repository and inspect diffs before merging.
- Do not print sensitive values in CI logs, plan summaries, outputs, or PR comments.
- Protect state and plan artifacts because they may contain sensitive data even when source code has no secrets.
- If a secret is committed, revoke or rotate it immediately; deleting the line in a new commit does not remove the secret from Git history.

A Terraform variable marked `sensitive` helps suppress value display in some outputs, but does not guarantee the value stays out of state or plans. Reviewers and pipelines must apply corresponding protections to artifacts.

## Handling Conflicts and Concurrent Changes

Two pull requests may modify the same module or the same state. Git can report text merge conflicts in files, yet two changes can also merge cleanly as text while still conflicting at the infrastructure level.

For example, PR A expands a subnet CIDR, while PR B adds a new subnet based on the old address range. If both merge without re-review, configurations may overlap or the plan may shift significantly.

To reduce risks:

- Keep branches short-lived and update frequently from the main branch.
- Use CODEOWNERS or owner groups to coordinate changes on shared modules.
- Regenerate plans after merging or whenever state changes.
- Use backend locking when supported and limit applies to one at a time on the same state.
- Do not apply two independent plans concurrently to the same state.
- Define deployment ordering when stacks have cross-dependencies.
- When semantic conflicts arise, require authors to adjust configurations and generate fresh plans rather than merely resolving text conflicts.

State locking prevents certain concurrent writes, but does not resolve every conflict across PRs or changes spanning different states. Coordination still needs to be designed into CI/CD.

## Rollback, Revert, and Infrastructure Recovery

Git allows reverting a commit to create a new commit reversing code changes. However, reverting code does not automatically restore infrastructure to its previous state. The pipeline must generate a plan from the reverted code, review it, and apply an appropriate plan.

Not every infrastructure change can be reversed safely:

- Deleting volumes or databases can cause data loss.
- Replacing IP addresses or endpoints can disrupt clients.
- Schema or data changes may be incompatible with older application versions.
- Permission changes can lock out pipelines or services.
- Network route changes can sever connectivity to the deploying runner itself.

Therefore, high-risk PRs need concrete recovery plans: backups, snapshots, data forwarding, retaining old resources during transitions, or manual recovery steps. Do not casually write "rollback" without confirming which operations are reversible and their limits.

When an incident occurs, preserve commits, plans, logs, state snapshots, and post-apply results for investigation. If emergency out-of-band fixes on infrastructure are needed to restore service, update corresponding IaC code afterward once stabilized to avoid prolonged drift.

## Example: Reviewing a Cloud Access Permission Change

Suppose a team needs to allow a workload to read objects in a bucket. The IaC change updates an IAM policy. A good PR needs to clarify:

1. Which workload needs permissions and what is its usage purpose?
2. Which buckets and prefixes fall within the access scope?
3. Is only `GetObject` needed, or are bucket listing and data writing also required?
4. Which workload identity receives the policy and which environments are affected?
5. Does the plan modify an existing policy, create a new policy, or replace a role?
6. Are there policy conditions, encryption requirements, or source access restrictions that must be preserved?
7. After apply, how will you verify authorized access succeeds and out-of-scope access remains denied as intended?

Security reviewers evaluate least-privilege principles; platform reviewers confirm identities and dependencies; CI runs lint, policy checks, and plan. After merge, the production pipeline requires dedicated approval, applies the exact plan, and runs post-deployment permission checks.

This example shows IaC reviews must read both security intent and the actions the tool plans to take. A diff adding just a few lines of JSON can substantially broaden access permissions.

## Sample Checklist for Reviewers

Before approving an IaC PR, reviewers can verify:

**Goal and Scope**

- Change goal is clearly explained.
- Target module, account, project, region, and environment are accurate.
- Relevant resource-owning teams were requested for review.

**Code Quality**

- Resource, variable, module, and output names are clear.
- Dependencies are declared without creating unintended dependency cycles.
- Provider/module versions and lock files are managed.
- No secrets, state, plans, or auto-generated files were accidentally committed.

**Infrastructure Impact**

- Plan was generated from matching commits and inputs.
- No unexpected destroy/replace operations exist.
- Changes to networking, IAM, data, cost, and availability were evaluated.
- Configuration drift or out-of-band changes were investigated.

**Checks and Deployment**

- Mandatory CI checks passed and their limitations are understood.
- Post-apply checks and success criteria exist.
- Environment approvals align with risk level.
- Plan artifacts, state, and credentials are protected.
- Recovery plan aligns with the reversibility of the change.

## Common Mistakes

- **Commits with too many purposes:** reviewers struggle to spot risks and cannot isolate parts needing fixes. Split commits by related intent.
- **Uninformative commit messages:** history becomes hard to search and use during investigations. Record specific actions and rationale.
- **PRs saying only "update infrastructure":** lacks goal, scope, and impact. Provide descriptions and check results.
- **Reviewing only the diff and skipping the plan:** small code changes can trigger replacement or destruction of critical resources. Evaluate the plan alongside the diff.
- **Using plans from old commits:** plans no longer represent current code or state. Regenerate and review when inputs change.
- **Assuming approval equals apply:** code review and deployment approval are separate milestones. Enforce appropriate environment controls.
- **Granting production credentials to every PR:** untrusted code could abuse excessive permissions. Separate jobs and identities by trust level.
- **Allowing multiple pipelines to apply the same state:** can cause conflicts or unpredictable results. Use locking and deployment orchestration.
- **Believing a Git revert automatically rolls back infrastructure:** revert only changes code. You must plan, apply, and verify actual state.
- **Ignoring emergency out-of-band changes:** drift can linger and be overwritten by the next apply. Record and reconcile code after incident resolution.

## Conclusion

Commits and review requests create a traceable workflow for every IaC change. Commits record intent and content; branches isolate work; pull requests gather diffs, plans, checks, and discussions; reviewers evaluate correctness and impact; CI verifies conditions; deployment pipelines apply approved versions and retain evidence.

To keep the workflow reliable, teams need to keep changes focused, write clear descriptions, review both code and plans, protect secrets and artifacts, assign reviewer ownership, coordinate applies on shared state, and prepare realistic recovery plans. When these practices are applied consistently, infrastructure configuration becomes an asset with history, clear ownership, and control across its change lifecycle.
