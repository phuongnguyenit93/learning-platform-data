# Configuring the default branch and repository details on Bitbucket

## Learning objectives

After this lesson, learners can:

1. Identify the **default branch** (*main branch*) of a Bitbucket repository and distinguish it from the current local working branch.
2. Inspect and update repository details such as **display name, description, project, privacy level, and Git remote address**, within granted permissions.
3. Create the target branch before switching the default branch and execute a controlled migration from `master` to `main`.
4. Assess the impact of changes on **pull requests, branch restrictions, merge checks, Bitbucket Pipelines, webhooks, runners**, and related deployment tools.
5. Verify results using the Bitbucket UI and Git commands, while resolving common configuration errors.

This lesson belongs to the **Repositories** chapter of the **COLLABORATION_BITBUCKET** module. Accurate repository configuration provides the foundation for collaboration via branches, pull requests, and code reviews, while helping teams control changes and deliver safely in a DevOps workflow.

> **Scope:** UI steps are illustrated for **Bitbucket Cloud**. Menu locations, field names, administrative permissions, and features may vary by version or service plan; Bitbucket Data Center may use a different UI. Learners must check actual settings in their own workspace. Do not practice changing the default branch on a repository serving production without a plan and formal approval.

## 1. What is the default branch?

A Git repository can contain multiple branches: `main`, `develop`, `feature/add-login`, and `hotfix/payment-timeout`. Among them, the **default branch on Bitbucket** is the branch the platform treats as the primary starting point for many operations such as viewing code, opening the repository, and suggesting a target for collaboration workflows.

Teams often choose `main` as the default branch because it represents the stable integration line. However:

- The branch name **does not have to be** `main`: older repositories may use `master` or another name.
- The default branch **is not automatically protected** solely because it is selected as the default branch.
- The default branch **is not synonymous with the release branch** or production environment; an organization may deploy from commits/tags or another branch.
- Changing the default branch selection **does not automatically merge commits**, rename branches, or deploy code to runtime environments.

### 1.1. Distinguishing different types of "current branch"

| Concept | Belongs to | Meaning | How to check |
| --- | --- | --- | --- |
| **Repository default branch** | Bitbucket remote | Primary branch advertised by the repository for default operations | Check repository settings or inspect remote HEAD info. |
| **Checked-out branch** | Local machine | Where `git commit` records the next commit (in normal branch state) | `git branch --show-current`. |
| **Upstream/tracking branch** | Local Git config | Remote branch tracked by a local branch | `git branch -vv`. |
| **`origin/HEAD`** | Local reference to remote | Symbolic ref pointer cached locally by Git for `origin`'s default branch | `git symbolic-ref refs/remotes/origin/HEAD` (if present). |
| **Branching model** | Bitbucket settings | Branch conventions/types and supporting settings for branch organization | Check the Branching model section if available. |

**Common misconception:** After an administrator switches the default branch from `master` to `main` on Bitbucket, your machine **does not automatically check out `main`**. Local branches and tracking branches retain their previous configuration until you explicitly update them.

### 1.2. How the default branch affects work

```mermaid
flowchart LR
    A["Bitbucket repository"] --> B["Default branch<br/>main"]
    A --> C["Feature branch<br/>feature/order-check"]
    C --> D["Create pull request"]
    B --> D
    D --> E["Review + CI tests"]
    E --> F["Merge per policy"]
    F --> B
    B --> G["Pipeline/release<br/>per separate config"]
```

The default branch provides a shared reference point, but **review, merge, and deploy** steps require independent rules. For instance, selecting `main` as the default branch does not by itself guarantee that PRs must be approved, pipelines must pass, or only maintainers can merge.

## 2. Inventorying the repository before making changes

Before editing settings, the operator must confirm **they are working on the right repository** and know which branch holds the code version to preserve.

### 2.1. Verifying on Bitbucket

Open the repository in the right workspace and check:

1. The **Workspace** and **project** containing the repository.
2. The repository's **display name** and **slug** (the identifier used in URLs).
3. **Description**, Private/Public visibility, and owner contact info.
4. **Current default branch**, branch list, and latest commits.
5. Existing branch restrictions, merge checks, default reviewers, or approval policies.
6. Pipelines, webhooks, runners, integrated apps, and deployment configs that reference branch names.

Only edit settings when your account holds appropriate administrative permissions under the workspace/repository permission model. Users with read or PR creation rights **do not automatically** have permission to modify repo settings.

### 2.2. Checking with Git (without modifying remote history)

Open a terminal in an authorized clone:

```bash
git status
git remote -v
git branch -a
git branch -vv
git remote show origin
git ls-remote --symref origin HEAD
```

Meaning:

- `git remote -v` shows fetch/push URLs: confirms the right workspace and repo.
- `git branch -a` displays local branches and known remote-tracking branches.
- `git branch -vv` shows which remote branch each local branch tracks and whether commits diverge.
- `git remote show origin` typically displays the **HEAD branch** line; this command contacts the remote for fresh info.
- `git ls-remote --symref origin HEAD` queries the remote for the symbolic `HEAD` ref it advertises, for example:

```text
ref: refs/heads/main HEAD
9f2a...          HEAD
```

The `9f2a...` string is an illustrative SHA. This command confirms the remote advertises `main`; it **does not prove** the local machine has switched branches. Depending on Git server/protocol capabilities, responses may vary; verify directly on Bitbucket if unclear.

> **Safety rule:** Before changing the default branch, confirm the new branch already exists, contains the expected commits, where open PRs point, and who must approve the change.

## 3. Configuring repository information

Metadata helps others understand what the repository does and who owns it. Clear configuration also reduces the chance of opening PRs or sending pipelines to the wrong repo.

### 3.1. Important information fields

| Field | Meaning | Example for test repo |
| --- | --- | --- |
| **Repository name** | Display name in the UI | Checkout API |
| **Repository slug** | Identifier typically appearing in the Git URL | `checkout-api` |
| **Description** | Short summary of function and scope | "REST API for validating and processing Commerce orders." |
| **Project** | Groups repositories by product or capability | Commerce |
| **Visibility/Access** | Public or restricted viewer access | Private |
| **Default/Main branch** | Primary branch advertised by the repository | `main` |
| **Workspace** | Space managing the repository | `acme-engineering` |
| **Website/Related links** | Links to docs or product, if supported | Internal API/Runbook docs |

Not every field can be edited directly in every UI or service plan. **Display name, slug, URL path, and access permissions are distinct concepts**; do not assume changing one field always updates all others or preserves redirects.

### 3.2. Updating metadata via the UI

With an authorized account:

1. Open the right repository on Bitbucket Cloud and check the workspace/repo name at the top of the page.
2. Open **Repository settings**. In **Repository details** (or the corresponding config section), locate name, description, project, main branch, and access level fields.
3. Enter a short description stating **function**, **system scope**, and **owning team**. For example: "Commerce Checkout service; ordering API source code; technical owner: Checkout Team."
4. Double-check project, privacy status, and links before saving.
5. Save using the UI confirmation button and reopen the repository page to verify displayed metadata.

**Note:** Only change a repo from Private to Public with proper approval, as doing so can expose code and Git history externally. Conversely, switching a repo to Private can disrupt unauthenticated users, webhooks, or external services.

### 3.3. UI metadata vs. in-repository documentation

A short UI description serves as identification; the README documents detailed usage. A repo can define a minimal README:

```markdown
# Checkout API

Order processing service for the Commerce Platform.

## Ownership
- Engineering team: Checkout Engineering
- Support contact: internal Checkout channel

## Running Locally
See the team's development and testing guide.

## Contributing
Create a feature branch, open a pull request into the main branch,
and wait for automated checks and code review.
```

When applying this, replace illustrative info with real contacts. Never place passwords, private keys, or tokens in the README. If operations require linking to an internal runbook, only include URLs accessible to the intended audience.

### 3.4. What can renaming or moving projects affect?

The repository name/slug often appears in remote URLs and integration configs. Before changing the slug, moving workspaces, or moving projects:

- Inventory Git URLs used by developers, CI servers, and deployment tools.
- Check permissions, branch restrictions, merge checks, and reviewer groups at the destination.
- Check issue links, webhooks, pipeline status integrations, secrets, runners, and API apps relying on old identifiers.
- Verify the exact redirect/move behavior supported by the **current Bitbucket version**; do not assume all old links will keep working.
- Test permitted clone/fetch/push operations afterward and update administrative documentation.

If the repository URL changed intentionally, update your local clone:

```bash
git remote -v
# Replace only with the actual URL copied from the repository's Clone button after the change.
git remote set-url origin git@bitbucket.org:acme-engineering/checkout-api.git
git ls-remote origin
```

Changing a remote URL **does not change** the default branch. Those two tasks have separate scopes and verification steps.

## 4. Setting the default branch for a new repository

For a new repo, standardize on one integration branch before multiple contributors start opening PRs.

### 4.1. Case where the repo already has an initial commit

For example, when creating a repository with a README, Bitbucket created an initial branch. If the desired branch is `main`:

1. Open the repository and check the **Branches** list to see if `main` exists.
2. Verify `main` contains the intended baseline content. You can inspect the commit SHA in the UI and compare it with your local copy.
3. Open **Repository settings** and find **Main branch/Default branch** (typically under **Repository details** or branch configuration, depending on UI).
4. Select `main` from the list of existing branches and save changes.
5. Return to Source or repository overview to confirm `main` opens by default.
6. Verify remote HEAD and try opening a PR in the practice repo; confirm the target branch defaults properly.

If `main` **does not exist yet**, you cannot expect selecting a default branch to create the branch and data for you. Create the branch and push commits first.

### 4.2. Case of an empty repository

A completely empty remote repository has no commit history or branches to select yet. On your local machine, create a local Git repository and initial commit. Example when Git supports `git init -b`:

```bash
mkdir bitbucket-branch-lab
cd bitbucket-branch-lab
git init -b main
```

Create `README.md` in an editor:

```markdown
# Bitbucket Branch Lab

Test repository for configuring the default branch.
```

Then run:

```bash
git add README.md
git commit -m "docs: initialize branch lab"
git remote add origin git@bitbucket.org:acme-engineering/bitbucket-branch-lab.git
git push -u origin main
```

The URL is illustrative only; replace it with the **actual** URL copied from the empty repo's Clone button and use the right SSH/HTTPS authentication. Before pushing, run `git remote -v` to avoid pushing to the wrong target. If older Git does not support `git init -b main`, initialize with `git init` and rename the branch with `git branch -M main` after making the first commit.

After pushing, visit Bitbucket to inspect the `main` branch; if needed, set `main` as the default branch in Repository settings. **Do not assume every empty repo automatically picks your preferred branch name after the first push**; verify the actual configuration.

## 5. Safely switching the default branch from master to main

Suppose a long-lived repo has main branch `master`, and the team has agreed to standardize on `main` for new changes. The goal is to preserve history and controls during the switch.

### 5.1. Decisions and checks before switching

Before executing, the owner must ensure:

1. **Approval** from an authorized owner/maintainer for a real repo.
2. Inventory of open PRs targeting `master` and long-lived branches still depending on it.
3. Review of branch restrictions, merge checks, default reviewers, and branching model.
4. Search for CI/CD configs referencing `master` (e.g., `bitbucket-pipelines.yml`, Jenkinsfiles, scripts, webhook receivers, deployment configs).
5. Confirmation that the current commit on `master` is the intended baseline for `main`; verify build/test status on that commit.
6. Selection of a low-impact window and notification to members who need to update local tracking.
7. A rollback plan back to `master` if the change breaks integration flows, and **keeping the old branch** until verification finishes.

> **Caution:** If `main` already exists with its own commits, do not overwrite or force-push it. Compare histories and agree on a merge/rebase strategy per team workflow before making it the primary branch.

### 5.2. Creating main from master when main does not exist yet

On a clean clone, confirm you have permission to push a new branch:

```bash
git status
git remote -v
git fetch origin
git switch master
git pull --ff-only origin master
git switch -c main
git rev-parse master
git rev-parse main
git push -u origin main
```

This example assumes you have a local `master` branch, can fast-forward update it, and the remote does not yet have `main`. Both `git rev-parse` commands must output the same commit SHA if `main` was just branched from `master` with no extra changes. If `git switch master` reports no local branch, inspect `origin/master` and create a proper tracking branch rather than renaming branches arbitrarily.

After pushing, both `master` and `main` coexist on Bitbucket. Creating `main` **has not yet changed** the repository's default branch. If branch protections block direct pushes or restrict who can create branches, ask a maintainer to execute per approved workflow.

### 5.3. Setting up protections and workflows before the official switch

Before switching the default branch, administrators must review how configurations apply:

| Configuration | What to check |
| --- | --- |
| **Branch restrictions** | Do patterns previously covering `master` also cover `main`? Who can push/merge? |
| **Merge checks** | Are review, task, and pipeline/build conditions enforced on PRs targeting `main`? |
| **Default reviewers** | Are default reviewers applied to the new PR flow? |
| **Branching model** | Do development/production branches and branch prefixes reference the old branch? |
| **Pipeline triggers** | Do steps previously triggered only on `master` need to run on `main`? |
| **Deployment permissions** | Are deployment rights restricted by branch, environment, or approver? |
| **Webhooks and external CI** | Do event filters, scripts, and jobs match against the old branch name? |
| **Docs and automation** | Are clone guides, PR templates, release scripts, badges, URLs, or build configs hard-coding `master`? |

**Recommended order:** Prepare protections/integrations for `main` → test CI on `main` → switch default branch → verify PRs and releases → handle the `master` branch per plan. Do not delete `master` immediately after switching, because tools and teammates may still reference the old branch.

### 5.4. Switching the default branch in Bitbucket

An administrator performs:

1. Open the right repository and select **Repository settings**.
2. Under **Main branch/Default branch**, select `main` containing the desired commits.
3. Review the change carefully and save settings.
4. Return to Source/Branches to confirm `main` is the new default branch.
5. On a machine with Git read access, verify:

   ```bash
   git ls-remote --symref origin HEAD
   git remote show origin
   ```

6. Open or inspect a test PR to confirm the destination branch is genuinely `main`, rather than relying only on a UI suggestion.

Bitbucket may require extra permissions or hide the option in certain contexts. If blocked, verify roles/restrictions and involve the appropriate administrator; never force-push or alter permissions outside policy.

### 5.5. Guiding developers to update local machines

Members with existing clones should actively sync branch metadata:

```bash
git fetch origin
git remote set-head origin -a
git remote show origin
```

`git remote set-head origin -a` attempts to update the local `origin/HEAD` ref to match the HEAD branch advertised by the remote. This command does not check out a new branch. If the default branch's remote-tracking ref is not present locally yet, fetch first and re-check.

If you do not have a local `main` branch yet:

```bash
git switch -c main --track origin/main
git status -sb
```

If you already have a local `main` branch:

```bash
git switch main
git branch -vv
```

If local `main`'s upstream is incorrect, only after verifying the branch/commits, configure:

```bash
git branch --set-upstream-to=origin/main main
```

Feature branches with open PRs targeting `master` may need their destination changed to `main` in the UI, or have their base adjusted per team workflow. **Do not rebase or force-push shared branches** without agreement, because rewriting history can lose track of commits and disrupt reviews.

### 5.6. When to delete master?

Consider deletion only after:

- No pending PRs require `master`.
- CI/CD, deployment jobs, and webhooks operate on `main`.
- Branch protections/merge checks have been verified in practice.
- Developers and automated scripts no longer depend on the old branch.
- Someone owns the deletion decision and rollback/recovery plan.

**Deleting the branch is not mandatory** to complete a default branch change. Keeping the old branch during a transition period reduces risk, though you should clearly communicate that it no longer accepts new changes.

## 6. Impact on pull requests and code reviews

A pull request has a **source branch** and a **destination branch**. When creating a PR from `feature/order-validation`, the author must select the right destination branch the team integrates into.

After switching the default branch:

- The UI may suggest the new branch for PRs, **but you must still read the destination field before creating**.
- PRs opened before the switch may keep the old destination; do not assume the platform automatically updates every PR.
- Comments and approvals tied to the old diff may need re-review when changing a PR's destination, because the comparison scope has changed.
- Default reviewers and merge checks may depend on specific branch rules; verify policies actually apply to PRs targeting the new branch.
- If merge rules depend on build status, only approve when the build for the **exact commit/diff being merged** has passed.

**Example:** A PR from `fix/order-rounding` points to `master`. After the team switches to `main`, a maintainer compares the two branches and updates the PR destination to `main` if policy allows. Reviewers re-read the diff and check the pipeline on the updated target before approving.

Avoid "PR approved but merged to the wrong branch": source/destination fields, commit SHA, CI status, and approvers must all be verified together.

## 7. Impact on Bitbucket Pipelines and DevOps integrations

Bitbucket Pipelines reads configuration from `bitbucket-pipelines.yml` inside the repository. Many teams scope jobs by branch name, for example:

```yaml
# Example for a Node.js project with a test script
image: node:22

pipelines:
  branches:
    main:
      - step:
          name: Test main
          script:
            - npm ci
            - npm test
```

This example applies to the `main` branch under **branches**; it does not mean every repository has Node.js or can automatically run `npm test`. Pipelines must be enabled, with `package.json` and valid dependencies/scripts. **Declared branch names must match actual branches**.

### 7.1. Do not confuse pipelines.default with the Git default branch

YAML may contain:

```yaml
pipelines:
  default:
    - step:
        name: Run checks
        script:
          - echo "Running checks"
```

The `pipelines.default` key defines the fallback pipeline per Bitbucket Pipelines selection rules; **it does not declare or change the Git repository's default branch**. Changing the default branch on Bitbucket does not mean you must rename the `default` key in YAML.

### 7.2. Checklist when branch changes affect CI/CD

| Component | Risk | How to check |
| --- | --- | --- |
| **Pipeline branch filter** | Jobs only trigger on pushes to `master` | Update rules for `main` and run a test job. |
| **Pull request pipelines** | CI checks the wrong target branch or old policy | Open a test PR, verify commit/branch and test results. |
| **Deployment permissions** | Deploy jobs are not authorized from the new branch | Check permissions and approvers per environment. |
| **Webhooks** | Receiver ignores events because it filters on `master` | Check receiver config and test push/PR events. |
| **Self-hosted runners** | Jobs are rejected or no matching runner is found | Verify runner online status, labels/scope, and execution rights. |
| **External CI/CD** | Jenkins/GitHub Actions/other tools still check out old branch | Update branch specifier, scripts, and tokens if needed. |
| **Signing/release** | Tag/artifact build workflows reference the old branch | Test the release process in staging first. |

Switching the default branch **does not automatically grant permissions** to runners, webhooks, or production environments. Access rights and secrets must still follow least privilege; never put tokens into pipeline files or logs as a quick workaround.

## 8. Protecting the default branch

After choosing `main`, inspect repository policies:

| Control | Purpose |
| --- | --- |
| **Branch restrictions** | Restrict who can push/merge/perform actions on protected branches, per edition/plan capabilities. |
| **Merge checks** | Require review/test conditions before merge, if supported and configured to block. |
| **Default reviewers** | Suggest/assign reviewers per workflow; does not replace actual quality checks. |
| **Pipelines/test status** | Provide automated evidence of lint, unit tests, builds, and security scans. |
| **Repository permissions** | Only authorized people can edit settings, integrations, and merge rights. |

A baseline policy for a multi-person team:

1. Developers work on `feature/*` or `fix/*` and open PRs to `main`.
2. Appropriate reviewers inspect code and verify critical changes.
3. Required checks run against the exact code version being merged and pass.
4. Only users granted merge rights under policy merge code into `main`.
5. For urgent hotfixes, the team follows a documented and audited exception process.

**Distinguish warnings from enforcement:** Depending on service plan/settings, some merge checks may display warnings without strictly blocking; test on a practice repo to confirm enforcement is active. If you lack admin rights, propose configuration changes to a maintainer instead of expanding your own permissions.

## 9. Sample operational workflow for editing repository settings

To avoid missing side effects, teams can use the following workflow for **any default branch change or sensitive metadata edit**:

```mermaid
flowchart TD
    A["Identify repository and<br/>reason for change"] --> B["Inventory branches, PRs,<br/>permissions, and integrations"]
    B --> C{"Sufficient permissions and<br/>approved?"}
    C -- "No" --> D["Escalate request to<br/>maintainer/admin"]
    C -- "Yes" --> E["Prepare branch and<br/>dependent configs"]
    E --> F["Apply change<br/>in Bitbucket"]
    F --> G["Verify Git HEAD,<br/>PRs, CI/CD, and permissions"]
    G --> H{"Do checks pass?"}
    H -- "No" --> I["Remediate or safely roll back<br/>to previous config"]
    I --> G
    H -- "Yes" --> J["Update docs,<br/>notify team, and close"]
```

### 9.1. Real-world case: migrating `checkout-api`

The Checkout team manages `checkout-api` in the Commerce project. The repo currently uses `master`; three developers and an external CI system work with it. The team wants to standardize on `main` so all repos share one naming convention.

| Phase | Owner | Required outcome |
| --- | --- | --- |
| Preparation | Tech lead + maintainer | List of PRs targeting `master`, CI scripts using branch names, current protection policies. |
| Approval | Service owner / management | Decision, change window, and incident responder if issues occur. |
| Create `main` | Authorized developer | `main` exists with verified commits; `master` remains intact. |
| Update policies | Repository admin | Valid branch restrictions, merge checks, and review policy on `main`. |
| Switch default | Repository admin | Bitbucket shows `main` as main branch; remote HEAD reflects the change. |
| Verify integrations | CI/CD owner | Test push/PR, pipeline, and webhook run properly; staging deployment verified. |
| Handover | Tech lead | Instructions to update local tracking, notice for PR destination updates, updated README/runbook. |

If an external CI job still checks out `master` only, an administrator must update the CI config and re-run tests; **pointing new PRs to `main` does not automatically update CI scripts**. If rolling back to the old default branch is necessary, do so only after confirming `master` is still suitable and restoring the matching CI filters/rules. Never "roll back" via force-push that discards commits.

### 9.2. Minimal change record

Document:

- Workspace/project/repository and target URL.
- Requester, approver, implementer, timestamp.
- Old → new default branch, commit SHA of the new branch at cutover time.
- Verified branch restrictions/merge checks and CI/CD configs.
- List of PRs, scripts, or developers needing updates.
- Verification results and rollback/remediation plan if errors occur.

Never put tokens, private keys, or passwords into the change record.

## 10. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `main` missing from default branch dropdown | Branch does not exist on remote yet or has no commits | Create/push branch via allowed workflow, verify in Branches, and retry. |
| Repository edit section not found | Missing admin rights or different UI/version | Verify permissions, check Repository settings, or contact maintainer. |
| `git clone` still checks out `master` after switch | Remote HEAD not updated, different URL, or stale clone | Confirm right repo and `git ls-remote --symref origin HEAD`, re-check Bitbucket. |
| Local machine still on `master` | Local checkout does not auto-switch when server changes default | `git fetch origin`, check out/create local `main`, verify tracking. |
| Local `origin/HEAD` still points to `master` | Local ref not updated yet | `git fetch origin` and `git remote set-head origin -a`. |
| New/existing PRs still target `master` | Destination manually chosen or PR predates switch | Check, update destination per policy, and re-review diff if needed. |
| Pipeline does not run on `main` | Trigger or script only declares `master` | Update rules in `bitbucket-pipelines.yml`/external CI and test on `main`. |
| Cannot merge despite PR approval | Branch restrictions, merge checks, CI status, or permissions unmet | Read check messages, satisfy conditions, do not bypass arbitrarily. |
| Cannot push new branch | Missing write access/branch restriction or invalid auth | Check remote, role, and policy; ask authorized user to perform. |
| `non-fast-forward` or `main` already has different commits | Divergent branch histories | Fetch, compare commits, plan integration; do not force-push. |
| Old repo URL fails after rename | Slug/workspace or permissions changed | Copy URL from Clone, update with `git remote set-url`, verify permissions. |
| Webhooks or deployments stop working | Receiver/runner/secret/filter still depends on old identifier | Check receiver logs and config, update safely, and re-test. |

### 10.1. Quick diagnostic command set

Inside the clone of the repository to inspect:

```bash
git remote -v
git status -sb
git branch -vv
git fetch origin
git remote show origin
git ls-remote --symref origin HEAD
```

These commands observe state and fetch fresh metadata. `git fetch` updates local remote-tracking refs without merging commits into your checked-out branch. Before modifying repo settings, compare Git output with the Bitbucket UI.

## 11. Hands-on lab: configuring repo info and switching the default branch

**Context:** A team has a private repository `branch-settings-lab` in a test workspace. The repo already has a README on an initial `master` branch. The administrator permits the learner to practice switching the default branch and editing the repo description.

### Part A — Record initial state

1. Open the repo on Bitbucket and record display name, slug, project, privacy level, description, and default branch.
2. Clone the repo locally and run `git remote -v` and `git ls-remote --symref origin HEAD`.
3. Record the commit SHA of `master`, inspect active branch restrictions, and check enabled pipelines.
4. State at least two reasons for keeping the repo Private during this lab.

### Part B — Update information

1. Using valid permissions, open Repository settings.
2. Update the description to one sentence stating the lab's purpose and responsible team; only change the display name if the lab instructions permit.
3. Save and reopen the page to confirm the updated metadata.
4. Explicitly record **which fields changed** and which stayed the same. Do not change Public/Private or the slug unless instructed.

### Part C — Migrate master to main

1. From a clean clone, create `main` from `master` when `main` does not exist yet; compare commit SHAs.
2. Push `main` to the remote. If protection policies reject it, ask a maintainer to run it per workflow.
3. Review branch restrictions, merge checks, and CI triggers for `main`.
4. Using granted admin rights, set `main` as the default branch.
5. Run `git ls-remote --symref origin HEAD` and `git remote set-head origin -a`.
6. Create a feature branch `feature/update-lab-readme`; edit the README, commit, push, and open a PR targeting `main`.
7. Verify review and pipeline status; merge only when repo rules are satisfied.
8. Keep `master` until confirming all dependencies are handled.

**If you do not have admin rights:** Complete Part A and permitted local steps, then write a **change proposal** with a verification checklist. Never experiment on a company repo without authorization.

### Acceptance criteria

| Criterion | Evidence to submit |
| --- | --- |
| Accurate metadata | Screenshot of repo info or record of name, description, project, and Private status. |
| Accurate default branch | Bitbucket displays `main` and remote HEAD check returns `refs/heads/main` when supported by server. |
| Preserved history | Initial SHA of `master` and `main` match at branch point; no force-push. |
| Correct PR target | Test PR has destination `main` and source as the feature branch. |
| Quality controls | Verified branch restrictions/merge checks and CI status; noted what is enforced under current plan. |
| Uninterrupted DevOps | Relevant pipeline filters, webhooks/runners, and deploy rights reviewed and tested if present. |
| Rollback plan | Knows how to re-select the old default branch if needed and avoids deleting branches prematurely. |

## 12. Self-check questions

**1. Does switching the default branch from `master` to `main` automatically rename the old branch?**  
No. `main` must exist on the remote first, then the default branch selection is updated. `master` continues to exist until deleted.

**2. Why does Bitbucket show `main` while the terminal still reports being on `master`?**  
Because the checked-out branch is **local** state and does not switch automatically when Bitbucket settings change. You must fetch and explicitly check out/create local `main`.

**3. How do you verify which default branch the remote advertises?**  
Use Repository settings/Branches or run `git ls-remote --symref origin HEAD` and inspect the symbolic `HEAD` ref, if supported by the server.

**4. Does switching the default branch automatically require PRs to be reviewed or tests to pass?**  
No. Branch restrictions, merge checks, and pipelines must be configured separately; verify enforcement capabilities under your service plan.

**5. Does `pipelines.default` mean the pipeline only runs on the Git default branch?**  
No. That is a Pipelines configuration selection key, not where the repository's Git default branch is set.

**6. Why must open PRs be reviewed after switching from `master` to `main`?**  
Because they may still point to the old branch; changing the destination can alter the diff and check results that require review.

**7. Does changing a repository's display name always mean the clone URL changes?**  
Do not assume so. Distinguish name from slug, check the current Clone URL, and evaluate impacts on CI/CD, webhooks, and developers.

**8. If remote `main` already has a different history, should you force-push `master` onto `main` to save time?**  
No. Compare commits and coordinate with a maintainer on a valid integration path to preserve history.

## Summary

The **default branch** is a key Bitbucket repository configuration: it gives the whole team a shared reference point when viewing code and creating pull requests. **Repository information** such as name, slug, description, project, and privacy level clearly identifies and governs the codebase. When setting or changing the default branch, create the branch properly first, verify commits, update review/merge rules and DevOps integrations, and re-verify via Bitbucket and Git. A safe transition preserves necessary history, maintains least privilege, and includes a contingency plan if pipelines, PRs, or releases are affected.
