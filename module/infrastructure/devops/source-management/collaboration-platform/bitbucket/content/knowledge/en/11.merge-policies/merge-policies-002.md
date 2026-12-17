# Protecting the Main Branch from Direct Pushes, Deletion, and History Rewrites

The `main` branch is typically the integration point for reviewed and tested changes, and often serves as the input for Bitbucket Pipelines to package or release software. If a team member accidentally pushes a broken commit directly, deletes the branch, or runs `git push --force` to alter shared history, the entire team can lose track of verified versions or ship the wrong source code. The solution is to **protect the main branch with multiple independent rules** rather than simply asking everyone to "be careful."

In the **COLLABORATION_BITBUCKET** module, development teams organize collaboration on Bitbucket using workspaces, Git repositories, permissions, branches, pull requests (PRs), code reviews, merge checks, Pipelines, webhooks, runners, and security controls. This lesson explains how to design, configure, and verify integrated branch protection policies for **Bitbucket Cloud**; Bitbucket Data Center has different screens and management rules, so Cloud instructions cannot be applied verbatim.

> **Key principle:** Repository Write permission **does not mean** being allowed to push, delete, or rewrite history on every branch. Bitbucket Cloud uses **branch restrictions** to control those exact actions per branch or branch name pattern.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the risks of **direct pushes**, **branch deletion**, and **history rewrites** on `main`.
2. Distinguish **Repository Write/Admin** permissions, **branch Write access**, **Merge access via pull requests**, options allowing deletion/history rewrites, and **merge checks**.
3. Configure branch restrictions for `main` in Bitbucket Cloud so normal changes go through PRs.
4. Apply policies at the repository or project level and detect overlapping rules.
5. Non-destructively verify whether the main branch is protected and handle rejected push messages.
6. Establish exceptions for emergencies or automation following the principle of least privilege.
7. Distinguish review/CI conditions from Git-layer protections and know how to respond when an incident occurs.

## 2. Three Distinct Risks to `main`

| Risk | Example | Potential Impact | Primary Control |
| --- | --- | --- | --- |
| **Direct push** | A member with Write runs `git push origin main` without opening a PR. | Commits enter `main` without PR review, approvals, or merge checks; may trigger pipelines. | Restrict **Write access** on `main`, allowing only authorized groups to merge **via pull requests**. |
| **Branch deletion** | A user accidentally deletes the remote `main` branch. | The integration branch no longer exists as a normal ref; tools and pipelines depending on that branch name can fail. | **Keep** `Allow deleting this branch` **unchecked** in the branch restriction. |
| **History rewrite** | A user force-pushes a rebased history onto `main`. | Older commit IDs may vanish from branch history, causing clone divergence and complicating release traceability. | **Keep** `Allow rewriting branch history` **unchecked**; allow only valid updates. |

These three controls **must be evaluated separately**. Prohibiting branch deletion alone does not prohibit direct pushes. Prohibiting force-pushes alone does not force commits through PRs. Requiring 2 approvals also **does not block direct pushes** if users are still allowed to push straight to `main`.

### 2.1. Illustration: Rewritten Git History

Suppose `main` currently holds three shared commits:

```text
A --- B --- C                 origin/main (before incident)
       \
        D --- E               new history a user wants to push
```

A normal push updates the ref when new commits extend the existing history. Conversely, a **non-fast-forward push** attempts to move the ref from `C` to `E` even though `E` does not contain `C` in its ancestor chain. Such an operation normally requires a **force push**, which is precisely the risk that history-rewrite protection is designed to block.

Commands such as `git commit --amend` or `git rebase -i` can **rewrite local history**; Bitbucket does not stop users from running these locally. Branch rules protect the **remote ref** when Git attempts to push rewritten history to `main`. Even `git push --force-with-lease`—safer than `--force` in certain collaborative workflows—is still an action capable of rewriting history and **must not be used to bypass** main branch policies.

## 3. Control Layers Must Work Together

```mermaid
flowchart LR
    U["Developer<br/>Repository Write"]
    F["feature/PAY-184-validation<br/>push for task"]
    PR["Pull request<br/>review and CI"]
    MC["Merge checks<br/>per plan/config"]
    MAIN["main<br/>protected"]
    G["Direct push / delete / force-push<br/>unauthorized"]
    U --> F --> PR --> MC -->|"User with merge access"| MAIN
    U -.-> G
    G -.->|"Branch restriction rejects"| MAIN
```

Each layer answers a different question:

| Layer | Question | Managed Target |
| --- | --- | --- |
| **Repository/project permissions** | Who can read and contribute to the repository? | Read, Write, Admin, and permissions inherited from the project. |
| **Branch write restriction** | Who can directly update the `main` ref? | List of users/groups granted **Write access** for the branch. |
| **Merge access via pull requests** | Who can merge a PR into `main`? | Users/groups permitted to merge via PR. |
| **Allow deleting this branch** | Is deleting this branch ref allowed? | Controls remote branch deletion. |
| **Allow rewriting branch history** | Are updates that alter ref history allowed? | Controls force/non-fast-forward updates. |
| **Merge checks** | Does the PR have approvals, zero open tasks, passing builds, etc.? | Pre-merge review/CI conditions. |
| **Pipelines and release policies** | Is the integrated commit eligible to build/deploy? | CI/CD jobs, secrets, runner permissions, and environments. |

Anyone with **Repository Admin** permission can manage relevant settings; therefore, limit Admin accounts and govern policy changes. Admin permission **is not a justification** for routinely pushing directly; exception mechanisms must be separately approved.

## 4. Recommended Policy for a Collaborative Repository

Suppose hypothetical workspace `acme-eng` has project `PAYMENTS` and private repository `checkout-api`. The team designates `main` as the protected integration branch while developers work on `feature/*`.

| Role/Group | Push `feature/*` | Direct Push `main` | Merge PR into `main` | Delete/Rewrite `main` |
| --- | :---: | :---: | :---: | :---: |
| `payments-developers` with Repository Write | Yes | **No** | No, unless also granted merge access | **No** |
| `payments-reviewers` with read and review access | Per repository permissions | **No** | Only if granted appropriate permission | **No** |
| `release-maintainers` with appropriate Write and merge authorization | Yes | No in normal workflow | **Yes**, once PR and conditions pass | **No** |
| Emergency `break-glass` account with restricted access | As needed | Only if explicitly exempted by org with approval | Per granted scope | Not by default; separate exception requires approval |
| Test-only Bot/CI | Read source per appropriate credential | **No** | **No** | **No** |

This is a **target matrix**, not permissions automatically created by naming groups. You must actually configure repository/project permissions, branch restrictions, and API credentials, and verify effective permissions for each group.

**Prefer a workflow with no routine direct writers** on `main`. If the UI allows leaving the list empty under "Only specific people or groups have write access," that moves toward rejecting direct pushes by everyone in normal workflows; verify that PR merging still works for the group granted **Merge access via pull requests**. Where organizations require an emergency maintenance account, specify who holds it, duration, approval, and auditing rather than broadening access for an entire group.

> **Permission relationship note:** Per Atlassian's examples, users/groups selected under **Write access** can simultaneously gain merge-via-PR permission. Therefore, do not add a large group to the `main` push list just so they can merge. Design **Merge access** separately.

## 5. Configuring Branch Restrictions for `main` in Bitbucket Cloud

### 5.1. Pre-Configuration Prerequisites

The operator needs appropriate repository administrative permissions, visibility into user/group lists, and clarity on the actual destination branch. Before making changes:

1. Confirm the **correct workspace/repository** via URL, slug, and project rather than display name alone.
2. Verify whether the repository uses `main` or another default branch name (e.g., `master`, `develop`). A rule on `main` **does not protect** `master`.
3. Inspect existing rules at both **repository and project** levels to avoid conflicting or uncontrolled overlapping rules.
4. Identify who is permitted to merge PRs and who is responsible for configuration changes if pipelines/production fail.
5. Agree on review/CI thresholds: e.g., at least 1 approval, zero unresolved tasks, and passing builds on the latest commit, keeping Premium notes from Section 8 in mind.

Do not alter policies on a real repository without an assigned task and authorized permissions. Safe practice can start in a **private test repository**, moving to the real repository after the approach is approved.

### 5.2. Opening Branch Restrictions

Typical path in Bitbucket Cloud:

1. Sign in to Bitbucket Cloud and open repository `checkout-api`.
2. Next to the repository name, select **More actions (…) → Settings**.
3. Under **Workflow**, select **Branch restrictions**.
4. Review the existing restrictions list; select **Add a branch restriction** to add a rule.
5. Under **Branch or pattern / By name or pattern**, choose exact `main`. Do not use the `*` pattern unless intentionally protecting every branch.

Tab/menu labels may be updated by Atlassian. If the repository inherits project-level rules, also inspect `Project settings → Branch restrictions`; do not evaluate effective enforcement from the repository list alone.

### 5.3. Restricting Direct Pushes While Allowing PR Merges

Under **Branch permissions** for the `main` rule:

1. Under **Write access**, select **Only specific people or groups have write access**.
2. **Do not select the entire developer group.** Per policy, leave the list empty if the UI supports it and the goal is zero direct pushes; if an exception is needed, add only the approved maintainer/bot.
3. Under **Merge access via pull requests**, select **Only specific people or groups have merge access** and add the `release-maintainers` group.
4. Verify effective merge permission for this group; operators still need appropriate repository permissions and must satisfy branch restrictions.
5. Do not grant direct write access solely so someone can merge. Carefully verify the relationship between the two permission groups shown on screen before saving.

**Expected outcome:** Developers can `git push` to `feature/PAY-184-validation` and open PRs, but **cannot push commits directly** to `main`. Users assigned merge access can use the PR workflow to land changes on `main` after review and checks.

### 5.4. Disallowing Deletion and History Rewrites

In the branch restriction settings for `main`, keep both options **disabled**:

- **Allow deleting this branch:** **OFF / unchecked**. The UI may phrase the state as **Deleting this branch is not allowed**.
- **Allow rewriting branch history:** **OFF / unchecked**. Prevents users from force-pushing rewritten history onto the main branch.

These checkboxes **allow** dangerous operations; they are not "Enable protection" checkboxes. **Checking both boxes** produces the opposite of the protection goal. After configuring, verify the rule summary explicitly states that deleting and rewriting history are disallowed.

Per official documentation, Bitbucket Cloud supports dedicated `delete` and `force` restriction types. Exact checkbox names and positions in the UI may vary by update; do not use the API or outdated guides without understanding the meaning of the `value` flag. Before enforcing, compare against the displayed configuration and verify in a test environment.

### 5.5. Saving and Verifying Scope

1. Select **Save**.
2. Return to the branch restrictions list to confirm a rule exists for exact `main`.
3. Inspect the summary: who has **Write access**, who has **Merge access**, and whether **Delete** or **Rewrite history** are allowed.
4. Check other restrictions matching `main`, such as `*`, `release/*`, or project-level rules.
5. Have representatives from developer, maintainer, and CI roles confirm effective permissions per the Section 11 matrix.

A configuration that "looks right" is not enough; what matters is **effective permission** when all rules and user permissions combine.

## 6. Applying Policies at the Project Level

If project `PAYMENTS` contains repositories `checkout-api`, `billing-worker`, and `payment-webhooks`, all requiring `main` protection, a project admin can configure branch restrictions **at the project level** to apply across all repositories in the project.

General steps:

1. In the workspace, open **Projects → View all projects**.
2. Select project `PAYMENTS`.
3. Select **More actions (…) → Settings → Branch restrictions**.
4. Select **Add a branch restriction**, choosing branch or pattern `main`.
5. Configure Write/Merge access, deletion, and rewrite settings per project policy.
6. Save, then verify enforcement in **each repository**.

The advantage of project-level rules is preventing missed configurations on new repositories. The risk is that changing one project rule can affect **multiple repositories immediately**. Ensure every repository in the project uses the same main branch name; if a repository uses `master` or `production`, a `main` rule will not automatically cover it.

### 6.1. Patterns and Overlapping Rules

| Scope | Example Rule | Purpose |
| --- | --- | --- |
| Single main branch | `main` | Protects only one specific branch name. |
| Release branches | `release/*` | Applies restricted workflow across multiple release branches. |
| Every branch | `*` | Extremely broad scope; impact must be carefully assessed. |
| Branching model branch type | `production` / `development` | Applies by branch type configured in the branching model. |

A repository may match both `main` and `*`, or have both project-level and repository-level restrictions. Atlassian notes that overlapping outcomes may **not simply be "most specific rule wins"**; for example, two different allowlists may combine permissions contextually. Never guess precedence order. Inspect all rules, action types, and **test effective permissions on a test repository/branch** before rolling out widely.

Do not equate **Branching model** (branch naming/grouping and workflow hints) with **Branch restrictions** (actual enforcement rules). Having a `feature/` prefix in the model does not mean `main` is automatically protected.

## 7. Why Block Direct Pushes Even When PRs and Merge Checks Exist?

A healthy PR workflow typically runs as follows:

```mermaid
flowchart TD
    D["Developer: Repository Write"]
    F["Push feature branch"]
    PR["Open PR into main"]
    R["Review / comments / tasks"]
    CI["Pipelines / CI per commit"]
    M{"Merge access and checks valid?"}
    MAIN["Merge PR into main"]
    DENY["Direct push into main"]
    D --> F --> PR
    PR --> R --> M
    PR --> CI --> M
    M -->|"Pass"| MAIN
    D -.-> DENY
    DENY -.->|"Blocked by branch restriction"| MAIN
```

If someone still has permission to push directly to `main`, they can **merge branches locally and push the result**. In Bitbucket Cloud, a PR can sometimes be detected as Merged once the associated commits appear on the destination branch, **even if the PR's merge checks did not pass**. That is not evidence the PR passed intended controls, which is why the direct push path must be locked down. Technical reference: [Atlassian — Why a pull request is merged despite failing the merge checks?](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/).

In practice, the **Git/branch permissions layer** decides whether updating the `main` ref is allowed, while the **PR/merge checks layer** decides whether a proposed merge in the UI meets review standards. Use both to eliminate workflow bypasses.

## 8. Coordinating Merge Checks with Branch Permissions

Bitbucket Cloud lets you configure **merge checks** for PRs targeting a given branch/pattern:

| Merge Check | Example Scenario | What to Verify |
| --- | --- | --- |
| **Minimum number of approvals** | At least 1–2 reviewers agree. | Appropriate reviewers and approvals remain valid after new commits. |
| **Minimum number of approvals from default reviewers** | Designated reviewers required per policy. | Default reviewers group is configured properly. |
| **No changes are requested** | No active request-changes state. | Author addressed feedback and reviewer cleared the status. |
| **No unresolved pull request tasks** | Critical tasks have been resolved. | Tasks are not merely marked done superficially. |
| **Minimum number of successful builds for the last commit** | CI passes on the newest commit. | Do not rely on a green build from an older commit. |
| **Maximum number of commits behind destination branch** | PR is not too far behind `main`. | Sync branch appropriately to reduce conflicts. |

**Important plan limitation:** On Bitbucket Cloud, checks may display as **advisory/warnings**. To block merges when one or more checks fail, you need **Bitbucket Premium** with **Prevent a merge with unresolved merge checks** enabled. Seeing "1 approval required" on screen **does not prove** the Merge button is locked for authorized users unless the workspace has the proper enforcement mechanism enabled.

Branch restrictions block unauthorized Git updates **regardless of whether you have Premium**; merge checks act as an additional PR control layer. After configuring, use a dummy PR in a test repository to observe warning vs. blocked behavior on your exact plan.

### 8.1. Pipelines Must Check the Right Commit

If a Node.js project has `package-lock.json` and an `npm test` script, an illustrative PR pipeline configuration is:

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: PR unit tests
          script:
            - npm ci
            - npm test
```

This is only a **CI example**, not a branch protection setting. Pipelines must be enabled, the project must support those commands, and secrets must be managed securely. A build status only applies to the commit/job that actually ran; a green job does not replace business/code review. Runners execute jobs per configuration and do not grant permission to bypass branch restrictions.

### 8.2. Automation Allowed to Push to `main` Is a Sensitive Exception

Bitbucket Cloud supports configuring **Pipelines write access** for pipelines running from specific **trusted source branches**—for example, a release job from `release/*` needing to update a version file on `main`. If you choose to use this exception:

- Specify the exact trusted pipeline source branch and required operational scope.
- Assess the risk that scripts on the permitted branch could be modified or influenced by unreviewed PRs.
- Use minimal scopes/credentials; manage secrets and lock down runners.
- Monitor bot-authored commits and record rationale, timestamp, and exception approver.
- Never grant push privileges to all pipelines or share one Admin API token across all jobs.

Whenever direct writes are not strictly required, have the bot **create a branch + PR** just like a developer. This is usually cleaner for keeping review and merge checks uniform.

## 9. Verifying Policies Safely Without Breaking `main`

**Never run delete or force-push commands on real `main` to test.** A single mistyped test command can cause damage if configuration is incomplete. Verification should combine inspecting settings, running non-destructive commands, and practicing on a **sandbox repository with non-critical data**.

### 9.1. Inspecting State with Read-Only Commands

In an authenticated clone:

```bash
git remote -v
git branch -a
git ls-remote --heads origin main
git fetch origin
git log --oneline --graph --decorate -n 12 origin/main
```

These commands **do not delete or force-push** branches. They confirm the remote and current refs. `git ls-remote` cannot verify whether pushes to a branch are locked; cross-check the UI or test behavior in a sandbox.

### 9.2. Role-Based Verification Matrix

| Check | Account | Expected Result | Safe Practice |
| --- | --- | --- | --- |
| Developer pushes feature branch | Developer with Write | Succeeds when branch has no other restrictions. | Push only a test branch, e.g., `feature/permissions-smoke`. |
| Developer pushes directly to `main` | Developer without branch Write | **Denied**. | Inspect configured permissions; test against a `protected-test` branch in a sandbox instead of real `main`. |
| Maintainer merges eligible PR | Group with Merge access | Succeeds if permissions and policy permit. | Small PR in sandbox; check destination SHA after merge. |
| Regular user deletes protected branch | Not allowed to Delete | **Denied**. | Test deletion only on a **recoverable test branch** in a sandbox; never delete production `main`. |
| Regular user force-pushes protected branch | Not allowed to Rewrite | **Denied**. | Use a sandbox with backed-up commits and a test branch; never force-push production `main`. |
| PR missing approval or build | Has Merge access | Warns or rejects **depending on plan and enforcement**. | Observe checklist on a test PR; check Premium config. |
| Automated pipeline pushes to `main` | Credential/job | Denied unless a trusted exception is granted. | Check pipelines write access and scopes before testing a sandbox job. |

**Do not treat `git push --dry-run` as definitive proof that the server will block a real push**: a dry-run may not traverse every server-side check performed during an actual ref update. Verify using saved policies and sandbox behavior.

### 9.3. Commands to Recognize as Dangerous

The commands below are **examples to avoid on protected branches**—**do not run** them in practice on real repositories:

```text
# ILLUSTRATION OF DANGEROUS ACTIONS — DO NOT RUN ON MAIN
git push origin main                     # direct push bypassing PR
git push --force origin main             # attempts to rewrite history
git push --force-with-lease origin main  # still capable of rewriting history
git push origin --delete main            # attempts to delete branch ref
```

`git push origin main` is not inherently wrong everywhere; it only violates workflow when a team requires `main` to be updated via PR. By contrast, both force-pushing and deleting remote `main` are high-risk actions and must not be used to "test if protection works."

## 10. Handling Rejected Pushes

Git error messages may contain `pre-receive hook declined`, `permission denied`, or restricted-branch details. Distinguish the causes:

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Push to `feature/*` rejected | Missing Repository/Project Write, wrong/expired credential, another branch restriction. | Check permissions, token/SSH, and exact remote/branch. |
| Direct push to `main` rejected | **Expected policy:** direct writes disallowed. | Push to a feature branch and open a PR; do not ask for Admin just to bypass workflow. |
| `git push --force` to `main` rejected | **Allow rewriting branch history** is disabled. | Preserve `main` history; address changes with a new commit/PR. |
| Deleting `main` rejected | **Allow deleting this branch** is disabled or insufficient Write permission. | Keep `main`; do not remove protection to delete it. |
| PR missing approvals still shows Merge | Check may be advisory only on a non-Premium plan. | Check merge check config, plan, and enforcement setting. |
| PR Merge blocked even though reviewer approved | Missing merge access, open tasks, changes requested, failing CI, or out-of-sync branch. | Inspect checklist, permissions, and latest commit. |
| User had direct permission revoked yet can still push | Inherited permission from a group/project or pipeline exception. | Audit all permission sources and overlapping branch restrictions. |
| Bot cannot push version bump | Pipeline source branch untrusted, missing scopes, or branch write disallowed. | Check exception/bot settings per policy; prefer having the bot open a PR. |

### 10.1. Do Not Fix Rejections by Force-Pushing or Arbitrarily Switching Accounts

When `git push` is rejected as non-fast-forward, check whether the branch you are updating has received new commits:

```bash
git fetch origin
git status
git log --oneline --graph --decorate --all -n 25
```

If the error is a conflict caused by remote updates, use `merge` or `rebase` on your **feature branch** per team workflow, resolve conflicts, and re-test. Never force-push the main branch to override Git, as doing so can erase history paths and violate review policy.

## 11. Lab: Designing Branch Protection for the Payments Team

### 11.1. Scenario

The team owns repository `checkout-api` in project `PAYMENTS`:

- **An** and **Binh** are developers with Repository Write access to work on feature branches.
- **Chi** is a maintainer granted permission to merge PRs into `main`.
- **Dung** is in QA with Read access, needing to view PRs and build results.
- **Release bot** only updates the changelog via PR; it has no permission to delete or rewrite history.

Team requirements:

1. Developers introduce changes into `main` only via PR.
2. Deleting or rewriting history on `main` is prohibited.
3. Only Chi or the maintainer group can merge into `main`.
4. PRs require at least one approval and a passing build on the applicable commit; verify the Premium plan if hard blocking is required.
5. Bots must not use Admin permissions and have no direct push path to `main`.

### 11.2. Sandbox Repository Setup

**Step A — Preparation:** Create a team-approved test repository with a `main` branch and test developer and maintainer accounts. Do not perform destructive actions on production repositories.

**Step B — Branch restriction:** Open `Repository settings → Branch restrictions`; select `main` and configure:

- **Write access:** Do not grant to developers; configure a direct-writer exception only if approved.
- **Merge access via pull requests:** Authorized maintainer group.
- **Allow deleting this branch:** Off.
- **Allow rewriting branch history:** Off.

**Step C — Merge checks:** Configure minimum 1 approval and a successful build per workflow. If the organization has **Premium** and wants automatic merge blocking when checks fail, enable **Prevent a merge with unresolved merge checks**.

**Step D — Test valid flow:** An pushes `feature/permissions-demo` and opens a PR into `main`; Binh reviews; Pipelines runs (if configured); Chi merges once requirements pass.

**Step E — Verify restrictions:** Use a `protected-test` branch with equivalent restrictions to test rejecting direct push, delete, and rewrite **in the sandbox**, backing up needed commits first. Never test delete/force-push on real `main`.

### 11.3. Results Recording Template

| Scenario | Expected | Actual Result to Fill In |
| --- | --- | --- |
| An pushes feature branch | Allowed | PASS/FAIL, commit SHA, and error reason if any |
| An direct-pushes protected branch | Rejected | PASS/FAIL, sanitized error message |
| An deletes `protected-test` | Rejected | PASS/FAIL, ref status |
| An rewrites `protected-test` | Rejected | PASS/FAIL, commit status |
| Chi merges eligible PR | Allowed | PR ID, reviewer, post-merge SHA |
| Chi merges PR missing conditions | Rejected if Premium enforced; otherwise may warn | Plan/config and actual message |
| Release bot attempts push to `main` | Rejected if no exception exists | Credential/job, permission scope |

Do not mark "PASS" solely because the UI displays a rule: record **effective permissions**, test date, and operator. If any result differs from expectations, revisit settings and locate broader permission grants before continuing.

## 12. Responding When `main` Has Been Altered or Deleted

Branch restrictions lower risk, but **they do not replace monitoring and incident response**. If `main` is found to have been deleted or rewritten due to missing configuration, privileged accounts, or exposed tokens:

1. **Stop further changes:** pause jobs that can automatically push code, and check suspicious credentials and permissions. Do not rush to force-push a "probably correct" history.
2. **Preserve evidence:** timestamp, user or bot actor, before/after Git commit SHAs, related PR/CI/deployment records, and audit events if available.
3. **Cross-check trusted sources:** clones retaining commits, release tags, artifact/deployment records, CI runs, and maintainer records; identify **the exact commit to restore**.
4. **Assess impact:** pipelines, webhooks, runners, open PR destination branches, running builds, and clones tracking the branch.
5. **Restore via approved procedure:** only the maintainer/incident owner performs the appropriate recovery after backing up evidence and assessing the risk of losing other commits.
6. **Fix root cause:** restore branch restrictions, revoke/rotate exposed credentials, reduce direct writers, add monitoring, and run sandbox drills.

**Read-only** commands for inspecting a clone that still has history:

```bash
git fetch origin
git branch -a
git log --oneline --graph --decorate --all -n 40
git ls-remote --heads origin main
```

If a commit disappeared from remote history, copies may remain in local clones or other systems, though **recovery is not always guaranteed**. Never treat a personal machine's `git reflog` as a complete backup of the remote. Any action altering the main branch to recover data must be performed by the incident responder under an incident workflow, not as a routine exercise.

## 13. Misconceptions to Avoid

- **"Changing the default branch to `main` protects it."** False: default branch selects which branch opens/targets by default; protection requires dedicated **branch restrictions**.
- **"Repository Write lets you force-push everywhere."** False: branch restrictions can block deletion, history rewrites, and pushes on specific branches.
- **"Only Admins can merge."** False: users with appropriate repository permissions and **Merge access via pull requests** can merge without Repository Admin.
- **"Blocking merges via approvals is enough."** False: if direct push remains allowed, it provides a path into `main` outside PRs; furthermore, merge checks may only warn if unenforced.
- **"`Allow deleting this branch` = enable delete protection."** False: this option **allows** deletion. Turn it off to protect.
- **"`Allow rewriting branch history` = enable history protection."** False: this option **allows** rewriting. Turn it off to protect.
- **"Adding a `main` rule definitely overrides a `*` rule."** False: permissions can overlap; verify effective results.
- **"Project settings only affect existing repositories."** False: project-level rules apply across repositories in the project per policy, including repositories managed later.
- **"`--force-with-lease` is not a force-push."** False: `--force-with-lease` only adds an expected-ref check and still performs non-fast-forward updates.
- **"Merging a PR means it is deployed."** False: deployment and release are controlled by separate pipelines/approvals.
- **"Protecting `main` means banning Git changes everywhere."** False: allow developers to push feature branches for collaboration while locking down sensitive refs.
- **"Cloud and Data Center share the same branch protection API/UI."** False: Bitbucket Data Center uses separate branch permission groups and options; check your actual product, version, and admin permissions.

## 14. Administrator Checklist

- [ ] Correct workspace, project, repository, and true main branch name?
- [ ] Rule targets exact `main` or the approved branch type/pattern?
- [ ] Developers can push feature branches but have **no direct Write** on `main`?
- [ ] Users with **Merge access via pull requests** restricted by role?
- [ ] `Allow deleting this branch` is **OFF**?
- [ ] `Allow rewriting branch history` is **OFF**?
- [ ] Any overlapping `*` or project-level rules altering effective access?
- [ ] Repository Admin access and permission to edit branch restrictions limited and audited?
- [ ] Merge checks, approvals, tasks, and builds configured properly; **Premium enforcement** verified if hard blocking is required?
- [ ] Pipelines/bots/runners have only necessary permissions and do not unintentionally bypass via direct push?
- [ ] Tested the developer → PR → maintainer merge flow in a sandbox?
- [ ] Tested rejecting direct push/delete/rewrite on **`protected-test`** without touching production `main`?
- [ ] Assigned incident owner, evidence retention, and exception revocation process?

## 15. Self-Check Questions

**Q1.** A developer has Repository Write but lacks Write access on the `main` branch. Can they push directly to `main`?  
**Answer:** No. Repository Write permits contributing within scope, while branch restrictions can block direct updates to `main`.

**Q2.** To prevent deleting `main`, do you enable or disable `Allow deleting this branch`?  
**Answer:** **Disable** it, because this option **allows** deletion.

**Q3.** To prevent force-pushes and non-fast-forward updates on `main`, what do you choose?  
**Answer:** **Disable `Allow rewriting branch history`** in the relevant restriction, then verify in a test environment.

**Q4.** Why does requiring 2 approvals alone not guarantee `main` goes through review?  
**Answer:** Someone permitted to direct push can push commits straight to `main` outside a PR merge. You must restrict Write access and pair it with merge checks.

**Q5.** Must the group allowed to merge PRs into `main` also be allowed to push directly to `main`?  
**Answer:** No. **Merge access via pull requests** can be configured separately from direct Write access; verify effective permissions and the relationship between the two permission groups in the UI.

**Q6.** A PR has one approval but no green build yet. On a non-Premium plan, is the missing check guaranteed to disable the Merge button?  
**Answer:** Not guaranteed. Merge checks may only warn. Enforcement requires the Premium plan feature and enabling **Prevent a merge with unresolved merge checks**.

**Q7.** If a project has a `*` rule and a repository has a `main` rule, can you assume `main` automatically overrides `*`?  
**Answer:** No. Inspect all overlapping rules and verify effective permissions.

**Q8.** Is `git push --force-with-lease origin main` safe for verifying protection on production?  
**Answer:** No. It can still rewrite history if permitted. Test dangerous behavior only on a backed-up `protected-test` branch in a sandbox.

**Q9.** A bot needs to update a version file in `main`. What is the preferred first option?  
**Answer:** Have the bot create a branch and open a PR to preserve review/CI. Use **Pipelines write access** or a direct push exception only when genuinely needed and strictly controlled.

**Q10.** Should someone with Repository Admin directly push to `main` for "quick fixes" at any time?  
**Answer:** No. Admin is for configuration governance; bypassing review requires an explicit emergency procedure and separate approval/controls, not routine use.

**Q11.** After adding a rule, should you test it by trying to delete real `main`?  
**Answer:** **Never.** Inspect the UI and effective permissions, and test deletion behavior on a recoverable sandbox branch.

**Q12.** If someone accidentally force-pushes and drops commits from `main`, is the first step to immediately force-push the old history back?  
**Answer:** No. First stop further changes, collect evidence, verify the exact target SHA and impact, and then restore under an approved incident procedure.

## 16. Key Takeaways

To protect the main branch in Bitbucket Cloud, apply all of the following together: **(1) restrict Write access to prevent direct pushes; (2) grant Merge access via pull requests to authorized roles; (3) disable Allow deleting this branch; (4) disable Allow rewriting branch history; (5) configure review, CI, and merge checks appropriate for your plan; (6) verify in a sandbox and audit permissions periodically.** Protecting `main` does not slow down development: developers still work on feature branches, submit PRs, and collaborate in reviews for safe, traceable integration.

### Official References

- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): Write access, Merge access via pull requests, branch types/patterns, and overlapping permissions.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): project-level rules, applying across repositories, and Pipelines write access.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): accessing Branch restrictions, merge strategies, and PR management settings.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): merge checks and Premium enforcement requirements.
- [Atlassian — Branch restrictions REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/): push restrictions, delete prevention, rewrite prevention, and `push`/`force`/`delete` restriction types.
- [Atlassian — The delete button is disabled and unable to delete the branch](https://support.atlassian.com/bitbucket-cloud/kb/the-delete-button-is-disabled-and-unable-to-delete-the-branch-from-the-repository/): explains `Allow deleting this branch` state and deletion blocking conditions.
- [Atlassian — Unable to push: pre-receive hook declined](https://support.atlassian.com/bitbucket-cloud/kb/unable-to-push-to-repository-pre-receive-hook-declined-error/): analyzes Write permission errors and `Allow rewriting branch history`.
- [Atlassian — Why a pull request is merged despite failing the merge checks?](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/): risk of local merge plus direct push marking a PR as merged outside review.
- [Atlassian — Git fast forwards and branch management](https://support.atlassian.com/bitbucket-cloud/docs/git-fast-forwards-and-branch-management/): fast-forward, Git history changes, and branch management.
- [Atlassian — Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/): differences in rules and administration between the two products.
