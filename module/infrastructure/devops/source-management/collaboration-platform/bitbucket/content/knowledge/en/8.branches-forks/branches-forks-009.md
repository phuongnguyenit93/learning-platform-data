# Coordinating Feature Branches, Hotfix Branches, and Release Tags

## 1. Objectives and Context

In a development team, changes never arrive in an ideal sequence: developers are building new features, QA is testing the next version, and production may hit an urgent bug requiring an immediate fix. If every change went straight into a single branch, the team could easily ship unfinished features by accident or forget to bring an emergency fix back into the main development stream.

With **Bitbucket Cloud**, teams coordinate work using Git branches, pull requests (PRs), code reviews, branch restrictions, merge checks, and Pipelines; **Git tags** record the exact commit chosen for release. This lesson belongs to the **Branches and Forks** chapter of the Bitbucket collaboration module.

After this lesson, you can:

1. Distinguish **feature branch**, **hotfix branch**, **release branch** (optional), and **release tag**.
2. Choose the right base and destination branches for everyday changes, production fixes, and release preparation.
3. Use Git CLI to create, push, and inspect branches/tags; use Bitbucket to create PRs, gather reviews, and merge per granted permissions.
4. Port a hotfix back to development or actively maintained release branches so bugs do not regress.
5. Create an **annotated tag** after finalizing a release commit, push that single tag, and verify consistency with the build.
6. Combine merge checks, Pipelines, webhooks, and runners without bypassing security processes during emergencies.
7. Diagnose workflow mistakes and propose safe, verifiable resolutions.

> **Scope:** Guidance uses **Bitbucket Cloud** at https://bitbucket.org and Git CLI. Examples assume a hypothetical repo with `main` and `develop`; if your team only uses `main`, follow the simpler approach in section 3. File names, Jira issues, versions, and workspaces are illustrative only. Never run commands creating branches, pushing, or tagging on real repositories without assigned authorization.

## 2. Three Objects to Coordinate

| Object | Role | Lifecycle and outcome |
| --- | --- | --- |
| **Feature branch** `feature/APP-317-search` | Develops new functionality isolated from the stable line. | Starts from the development branch; passes PR and tests; usually deleted after merge. |
| **Hotfix branch** `hotfix/OPS-58-timeout` | Fixes urgent production incidents without pulling in unready features. | Starts from the running production commit or matching production branch; goes via PR into release line; synced back to development. |
| **Release tag** `v2.4.1` | Labels a version onto **one specific commit** for building, re-testing, or release traceability. | Should remain stable long-term; tags do not move as branches gain new commits. |

A **branch** is a Git reference that advances to new commits when updated. A **tag** is a named reference marking a commit milestone; by release convention, once published it must be treated as **immutable**. Naming a tag does not guarantee the code was built, deployed, or tested cleanly.

Streamlined Gitflow diagram:

~~~mermaid
flowchart TD
    M["main — production code"] --> H["hotfix/OPS-58-timeout"]
    H -->|"Hotfix PR into main"| M2["main — production fix commit"]
    M2 --> T["tag v2.4.1 — release milestone"]
    D["develop — next features"] --> F["feature/APP-317-search"]
    F -->|"PR + review"| D2["develop — feature integration"]
    M2 -. "Backport/forward-port fix via PR" .-> D2
    D2 --> R["release/2.5.0 — optional"]
    R -->|"Release PR"| M3["main — version 2.5.0"]
    M3 --> T2["tag v2.5.0"]
~~~

The diagram shows the **decision workflow**; Bitbucket does not automatically merge `main` into `develop`, create tags, or deploy when a PR is approved.

## 3. Choosing the Right Development Model

### 3.1. Single-Main-Branch Model

If the team integrates continuously and releases from `main`, short-lived branches all start from `main`:

~~~text
feature/APP-317-search   -> PR -> main
hotfix/OPS-58-timeout    -> PR -> main
v2.4.1                  -> tag on the commit in main after fix merges
~~~

Advantages are fewer long-lived branches and **no separate sync step back to `develop`**. The team must still know which commit runs in production: if `main` already has unreleased changes, a hotfix must branch from the **actual production tag/commit** and integrate carefully to avoid shipping unreleased features alongside the fix.

### 3.2. `main` and `develop` Model

In streamlined Gitflow:

- `main` is the production line; it accepts only changes passing release or hotfix processes.
- `develop` integrates upcoming features; feature branches normally open PRs here.
- `release/x.y.z` (if used) separates version stabilization from new feature work.
- `hotfix/...` resolves current incidents and must return to `develop` plus any maintained release branches.
- Tag `vX.Y.Z` marks the **exact commit** approved for release, typically on `main`.

| Criterion | Single integration branch | `main` + `develop` |
| --- | --- | --- |
| Feature PR target | `main` | `develop` |
| Hotfix PR target | `main` or designated production branch | `main` |
| Syncing hotfix after production fix | Upcoming features share `main`; check other maintenance branches | Must bring fix back to `develop` and active release branches |
| Release | Pick commit on `main` and tag | Merge from `release`/`develop` into `main`, verify, then tag |
| Complexity | Lower | Multiple PR streams and version controls |

No model fits every team best. **Pick one workflow, define PR sources/destinations and tagging points clearly**, then configure Bitbucket's Branching model to reinforce that habit.

## 4. Naming Conventions and Role Assignments

Suppose a team has private repository `commerce-api` in workspace `engineering-demo`, running version `v2.4.0` in production and preparing `v2.5.0`:

| Component | Example value | Role |
| --- | --- | --- |
| Workspace/repository | `engineering-demo/commerce-api` | Git repo requiring coordination. |
| Production branch | `main` | Contains only versions confirmed for release by the team. |
| Development branch | `develop` | Integration stream for upcoming features. |
| Feature branch | `feature/APP-317-search` | New work, unreleased. |
| Hotfix branch | `hotfix/OPS-58-timeout` | Fixes current production timeout. |
| Optional release branch | `release/2.5.0` | Prepares version 2.5.0. |
| Previous tag | `v2.4.0` | Production version milestone before incident. |
| Hotfix tag | `v2.4.1` | Patched version milestone. |
| Next release tag | `v2.5.0` | Version milestone once next release is approved. |

**Coordination roles:**

- **Developer:** works on feature/hotfix branches, runs tests, opens clear PRs, and addresses feedback.
- **Reviewer/tech lead:** evaluates scope, risk, tests, and change paths affecting production.
- **Release manager/assignee:** confirms release commit and version, creates and publishes tags per workflow.
- **DevOps/CI owner:** verifies Pipelines, runners, deployment variables, artifact reproducibility, webhooks, and rollback behavior.
- **Repository/project admin:** maintains Write/Merge permissions and appropriate branch restrictions and merge checks; reviews rule changes when an approved request arrives.

Never treat `hotfix` as an excuse to skip code review. During emergencies, teams can use a **pre-approved expedited review process**, prioritizing domain experts and relevant tests; exceptions must be recorded.

### 4.1. Branch and Version Conventions

~~~text
feature/<JIRA-KEY>-<short-goal>
bugfix/<JIRA-KEY>-<description>
hotfix/<JIRA-KEY>-<incident-description>
release/<major.minor.patch>
v<major.minor.patch>
~~~

Examples: `feature/APP-317-search`, `hotfix/OPS-58-timeout`, `release/2.5.0`, and `v2.4.1`. The name `v2.4.1` is a **tag**, not a `release/2.4.1` branch. If the organization uses date-based versions or build metadata, agree on that convention before releasing.

Apply semantic versioning as guidance if the product follows it: patch (`2.4.0 → 2.4.1`) for backward-compatible bug fixes; minor for backward-compatible features; major for incompatible changes. This is a **versioning convention**, not an automatic Git feature.

## 5. Preparation Before Making Changes or Patching Production

Before touching a branch, verify the workspace, repository, target branch, and Git identity:

~~~bash
git remote -v
git branch --show-current
git status
git fetch origin
git branch -a
git tag --list 'v2.4.*'
~~~

On an authorized machine, inspect the production branch commit:

~~~bash
git log -1 --format="%h %s" origin/main
git log -1 --format="%h %s" origin/develop
git ls-remote --tags origin 'refs/tags/v2.4.0'
~~~

The team must know the **actually running version** from deployment/release records. `main` may already hold newer undeployed commits; **never assume `main`'s latest HEAD equals running production code**. If a verified production tag exists, use it as the reference point to branch a hotfix or locate commits needing backport.

### 5.1. Coordination Checklist

| Question | Why verify? |
| --- | --- |
| Which build and tag/commit is currently running in production? | Avoid branching from the wrong base or releasing unready features. |
| Are unmerged feature PRs or stabilizing release branches open? | Avoid pulling out-of-scope changes into a hotfix. |
| Which branches are protected, and who may merge? | Never use broad write rights or force-push to bypass rules. |
| Which CI runs for PRs, branches, and tags? | Avoid confusing a green PR with a verified production artifact. |
| Who confirms the version and creates the tag? | Prevent two people tagging different commits with the same version. |
| Are dedicated runners, deployment secrets, webhooks, or production resources involved? | Requires controlling release actions and notifications. |
| Do rollback, monitoring, and post-deploy notification plans exist? | Shortens recovery time if a hotfix misbehaves. |

For active production repositories, clearly announce **release windows**, on-call responders, and go/no-go criteria; this is human coordination that Git commands alone cannot replace.

## 6. Flow 1 — Feature Branches Do Not Block Urgent Fixes

Suppose the team uses `develop` for feature integration. A developer builds APP-317 in a dedicated branch.

### 6.1. Create the Feature Branch from Development

~~~bash
git switch develop
git pull --ff-only origin develop
git switch -c feature/APP-317-search
git branch --show-current
~~~

After editing code or docs and running corresponding tests:

~~~bash
git status
git diff
git diff --check
git add src/search.js
git diff --cached
git commit -m "feat: add search filter (APP-317)"
git push -u origin feature/APP-317-search
~~~

`src/search.js` is an **example file only**; substitute real files in your repository. Never use `git add .` without checking untracked files, secrets, or out-of-scope edits.

### 6.2. Create a PR to the Right Branch

In Bitbucket, open the repository and select **Create → Pull request**. Verify:

~~~text
Source:      feature/APP-317-search
Destination: develop
Title:       feat: add search filter (APP-317)
Reviewers:   assigned team members
~~~

The PR description must include problem, changes, testing method, and risks. Reviewers inspect **Diff/Commits**, discuss, and add tasks if needed; Pipelines may run tests/lint per config. If defects remain, the developer commits and pushes **to the same source branch**—do not open a new branch just to address a comment.

Once the PR satisfies policies and an authorized user approves, merge into `develop`. **Do not merge this feature into `main`** just because an unrelated hotfix is occurring. Unready features must not ride along with a production patch.

### 6.3. When a Hotfix Happens Simultaneously

Suppose the feature PR is still under review when production hits a timeout error. The hotfix responder creates **another branch from production code**, while the feature developer keeps working on `feature/APP-317-search`. Both streams run concurrently:

| Stream | Main target | What to preserve |
| --- | --- | --- |
| Feature APP-317 | `develop` | May remain undeployed; never mixed into hotfix. |
| Hotfix OPS-58 | `main` / production line | Minimal change solely to fix the incident. |
| Hotfix sync | `develop` and active release branches | Future development also gets the fix; prevents regressions. |
| Hotfix tag | Merged commit on the release line | Exact version to build/deploy. |

## 7. Flow 2 — Fixing Production Issues with a Hotfix Branch

### 7.1. Identify a Safe Base Commit

If process guarantees `main` matches production:

~~~bash
git switch main
git pull --ff-only origin main
git switch -c hotfix/OPS-58-timeout
~~~

If production runs `v2.4.0` while `main` has moved ahead with unreleased changes, **branch from the verified production commit/tag** per release plan:

~~~bash
git fetch origin
git tag --list v2.4.0
git switch -c hotfix/OPS-58-timeout v2.4.0
~~~

Branching from a tag must be done **only when tag `v2.4.0` truly points to production and the hotfix branch name does not already exist**. A branch created from a tag is a normal Git branch and can receive new commits. When merging back to `main`, check diffs and history graphs because the target may have moved forward; bring only the fix into the maintained version. If multiple release lines run simultaneously, decide which maintenance branches receive the fix and how to avoid shipping other features.

### 7.2. Minimal, Testable Changes

For a timeout bug in a payment service call, the assignee:

1. Creates/adjusts tests reproducing the bug in a safe environment.
2. Fixes only the relevant code and verifies no out-of-scope behavior changes.
3. Runs regression tests, unit tests, lint/build, and checks needed configuration.
4. Documents the fix's impact on API compatibility, migrations, data, and rollback mechanisms.

Example commands after editing files in your editor:

~~~bash
git status
git diff --check
git add src/payment/timeout.js test/payment/timeout.test.js
git diff --cached
git commit -m "fix: handle payment timeout (OPS-58)"
git push -u origin hotfix/OPS-58-timeout
~~~

File paths are illustrative; use real project files. **Never commit secret keys, real `.env` files, or logs containing customer data.**

### 7.3. Open the Hotfix PR and Preserve Critical Controls

In Bitbucket Cloud:

~~~text
Source:      hotfix/OPS-58-timeout
Destination: main
Title:       fix: production timeout (OPS-58)
Priority:    incident/hotfix per team process
~~~

The PR description should state symptoms and impact, root cause, change scope, reproduction test, regression tests, risks, and post-deploy verification. Reviewers should inspect **Diff**, commits, access permissions, build results, and impact on unreleased features.

Bitbucket can configure **branch restrictions** blocking direct pushes to `main` and **merge checks** for approvals/builds/tasks. Whether checks are **enforced** depends on features/plan; if advisory only, never claim the system blocks unready merges.

If a hotfix is urgent and cannot wait for the entire standard process, use an **organization-approved exception mechanism**: record the approver, risks, scope, and incomplete test items. Never casually disable restrictions, direct-push code past checks, or share admin tokens.

### 7.4. Merge and Verify on the Production Branch

Once reviews and checks pass, an authorized user clicks **Merge** on the PR and confirms destination and merge strategy. Then sync your clone:

~~~bash
git switch main
git pull --ff-only origin main
git status
git log -3 --oneline
~~~

Inspect the **final commit ID on `main`**. If the PR used **Squash**, the commit ID on `main` differs from the original hotfix commit; if **Merge commit**, the branch tip may be a merge commit. The commit on the release line itself (or the commit confirmed by the release owner) is the target to tag.

> **A hotfix is not finished** just because the PR shows `Merged`: the team must still create the version milestone, port the fix back to development branches, deploy/verify in real environments, and update incident status.

## 8. Bringing Hotfixes Back to Development Branches

This is the step most commonly forgotten. If `develop` lacks the OPS-58 fix, the upcoming `v2.5.0` release could reintroduce the old bug into production. Therefore, open **a dedicated backport/forward-port PR or a reviewed sync PR**.

### 8.1. When You Can Open a PR Directly from the Hotfix Branch

When the hotfix branch still exists and its diff into `develop` contains only the fix, you can open a PR:

~~~text
Source:      hotfix/OPS-58-timeout
Destination: develop
Title:       backport: apply timeout fix to development (OPS-58)
~~~

Before creating it, use **Compare branches/tags** in Bitbucket to inspect commits and changed files. If merging an old-base production hotfix branch into `develop` produces unwanted diffs, **do not merge blindly**. Switch to creating a backport branch from `develop` and cherry-picking the exact fix commit.

### 8.2. When the Hotfix PR Was Squashed or Needs Selective Backporting

Select only a **regular non-merge commit** holding the verified fix; inspect with `git show` first:

~~~bash
git fetch origin
git log --oneline origin/main
git show --stat <non-merge-fix-commit>
git switch develop
git pull --ff-only origin develop
git switch -c backport/OPS-58-timeout
git cherry-pick <non-merge-fix-commit>
~~~

With merge commits, `git cherry-pick` requires specifying a parent and risks picking the wrong side; never experiment blindly with `-m`. If the commit on `main` bundles multiple changes, isolate just the fix or build a reviewed patch.

If cherry-pick reports conflicts:

1. Run `git status` to identify files needing resolution.
2. Resolve conflicts locally, removing `<<<<<<<`, `=======`, `>>>>>>>` markers.
3. Run tests, stage resolved files, then run `git cherry-pick --continue`.
4. If unable to resolve safely, run `git cherry-pick --abort` to cancel and coordinate with a maintainer.

Once content is verified:

~~~bash
git diff --check
git log -1 --oneline
git push -u origin backport/OPS-58-timeout
~~~

Open a PR from `backport/OPS-58-timeout` into `develop` requiring review and tests. If `release/2.5.0` was already branched from `develop` before the fix landed, check and apply **the same fix** to that release branch if the upcoming release still needs it.

**Avoid duplicate fixes:** After merging, check diffs and tests on `develop`/release branches; if the code was already fixed equivalently another way, do not cherry-pick twice. Record which branches received the fix in the PR and OPS-58 issue.

## 9. Applying an Annotated Tag to the Exact Release Commit

### 9.1. Tag Only After Finalizing the Commit

In Git, an **annotated tag** stores creator metadata, timestamp, and message, making it suitable for marking releases. A **lightweight tag** is just a bare reference name. Atlassian recommends working with annotated tags for Bitbucket; use annotated tags consistently in release workflows.

Before tagging `v2.4.1`, the release manager confirms:

- The hotfix PR merged into the code line used to build the release.
- Tests, approvals, and release gates passed or have an approved exception.
- The commit SHA matches the target build/artifact; `main` received no unintended changes.
- Tag name `v2.4.1` **does not exist on the remote** and does not collide with another milestone.
- Permissions and the account pushing the tag follow governance rules.

### 9.2. Verify the Commit ID Before Tagging

In an authorized clone:

~~~bash
git fetch origin
git switch main
git pull --ff-only origin main
git status
git log -1 --format="%H %s"
git tag --list 'v2.4.1'
git ls-remote --tags origin 'refs/tags/v2.4.1'
~~~

If `git status` is unclean or the tag already exists, stop and investigate. The last two commands check for the tag name **locally and on the remote**; never rely only on local `git tag --list`, as a teammate may have pushed a new tag to Bitbucket.

### 9.3. Create the Tag and Push Only That Tag

Assuming `main`'s HEAD is confirmed as the exact commit to release:

~~~bash
git tag -a v2.4.1 -m "Release v2.4.1: production timeout fix" HEAD
git show --no-patch --format=fuller v2.4.1
git rev-list -n 1 v2.4.1
git push origin refs/tags/v2.4.1
~~~

`git tag -a` creates a **local annotated tag**; `git push origin refs/tags/v2.4.1` pushes **that single tag** to the remote. A regular `git push origin main` **does not push tags**. Avoid `git push --tags` if your repo has experimental or unvetted local tags, because it pushes all tags.

### 9.4. Cross-Check on Bitbucket and Verify the Tag

~~~bash
git ls-remote --tags origin 'refs/tags/v2.4.1*'
git rev-list -n 1 v2.4.1
git log -1 --oneline main
~~~

For an **annotated tag**, `git ls-remote --tags` may return both the tag object ref and a peeled `^{}` line pointing to the commit; that is normal behavior. Compare the tag's **commit SHA** (`git rev-list -n 1`) with the approved release SHA, rather than comparing the tag object SHA directly against a commit.

In Bitbucket Cloud, open **Commits → Tags** or the Tags / Compare branches or tags view to locate `v2.4.1`. Inspect the commit, message, diff between `v2.4.0` and `v2.4.1`, and confirm builds/artifacts came from the exact SHA.

Bitbucket also supports creating a tag from a commit in the UI; however, for controlled release pipelines, teams should standardize **one tag-creation person/job, one version source, and one evidence record** to avoid duplicates.

### 9.5. Signed Tags and the Rule Against Modifying Published Tags

If the organization requires release provenance verification, use **signed annotated tags** per matching Git config (GPG or organization-specified signing backend):

~~~bash
git tag -s v2.4.1 -m "Release v2.4.1"
git tag -v v2.4.1
~~~

This is an **alternative to creating an unsigned annotated tag**—do not run both `git tag -a` and `git tag -s` for the same tag name. Signing succeeds only when signing keys and trusted verification are configured locally; never use dummy signatures for appearance.

Once a tag is published, **never move, delete, or force-push over it** just because a bug was found. If `v2.4.1` is flawed, create a fix and a new version (`v2.4.2`) or execute an approved rollback plan. Tools, webhooks, and build servers may have already recorded the old SHA; altering a tag breaks traceability.

> **Tag security:** Branch restrictions protecting Git branches should not be assumed to act as **tag protection policies** in Bitbucket Cloud. Segregate release job push rights, audit who has Write access, verify CI/CD gates before deployment, and archive tag/artifact SHAs as evidence.

## 10. When Using a Dedicated Release Branch

If version `v2.5.0` needs a stabilization testing phase, the team can branch `release/2.5.0` from `develop`:

~~~bash
git switch develop
git pull --ff-only origin develop
git switch -c release/2.5.0
git push -u origin release/2.5.0
~~~

Then:

1. Accept only approved release bugfixes and adjustments; keep new features out of the stabilizing branch.
2. Run version tests and verify migrations, release docs, configuration, and artifacts.
3. Open a PR from `release/2.5.0` to `main` (or designated production branch).
4. Once reviewed/merged, verify the actual commit on `main` before creating tag `v2.5.0`.
5. Bring fixes made in `release/2.5.0` back to `develop` if not already there; confirm via PR and tests.
6. Clean up the release branch per policy. If the organization supports multiple versions simultaneously, retain necessary maintenance branches instead of deleting them accidentally.

**A release branch does not replace a release tag:** `release/2.5.0` can continue receiving commits during testing; tag `v2.5.0` represents **one finalized commit** confirmed for release.

## 11. Automating with Bitbucket Pipelines, Webhooks, and Runners

Bitbucket Pipelines can run by **branch**, **pull request**, or **tag**. Per Atlassian docs, `pipelines: tags:` triggers when a **tag matching a pattern is pushed/created**, unlike `pipelines: branches:` which runs when commits are pushed to a branch.

Minimal example illustrating run conditions, **printing messages only**:

~~~yaml
pipelines:
  branches:
    "feature/*":
      - step:
          name: Feature checks
          script:
            - echo "Validate feature branch"
    "hotfix/*":
      - step:
          name: Hotfix checks
          script:
            - echo "Validate hotfix branch"
  pull-requests:
    "**":
      - step:
          name: Pull request checks
          script:
            - echo "Validate pull request"
  tags:
    "v*":
      - step:
          name: Verify release tag
          script:
            - echo "Validate release tag"
~~~

In real projects, replace `echo` commands with valid tests/linters/builds; if deploying, add **manual approval**, verify target environments, and protect secrets. Pattern `v*` is broad and can match non-SemVer tags; release jobs must **validate version and SHA** before using artifacts. When multiple pipeline rules overlap, multiple jobs may run; review rules and actual build minutes/costs.

| Signal | Meaning for the team |
| --- | --- |
| **Feature PR pipeline** | Checks changes before merging into `develop`/`main`. |
| **Hotfix PR pipeline** | Runs critical test suites before putting fixes onto the production branch. |
| **Tag pipeline** | Processes the release commit identified by the tag; may build artifacts, sign, or stage deployment if configured. |
| **Merge checks** | Links build status/reviews/tasks to mergeability; enforcement depends on plan/policy. |
| **Webhook** | Sends push, PR, and tag/build events to external services; verify idempotency and endpoint security. |
| **Runner** | Provides execution environments for select jobs; needs scoped permissions/secrets, not default production access. |

**Never treat a tag name alone as proof of successful release.** Release records should capture: commit SHA, artifact checksum/digest, environment, approver, deployment status, and smoke test results. If deployment fails, the tag still marks the commit while the release status is explicitly recorded as **failed/rolled back**.

## 12. Branch Restrictions, Merge Checks, and Release Permissions

Bitbucket admins can use **Repository settings → Branch restrictions** or project-level config to protect `main`, `develop`, and `release/*`. Common targets:

| Branch | Expected permissions | Desired merge conditions |
| --- | --- | --- |
| `main` | Restrict direct pushes; only authorized group can merge PRs. | Reviews, tests, approvals, and release rules. |
| `develop` | Developers can push feature branches; merge to `develop` via PR. | Tests and code review at team standard. |
| `release/*` | Only maintainers/release team edits during feature freeze. | Stabilization tests, release notes review. |
| `hotfix/*` | Incident responders create/push dedicated branch. | PR to production branch with risk review. |

**Merge checks** can suggest or block merges depending on configuration and Bitbucket plan; on Premium with enforced mode, PRs with unmet checks are blocked. A repository warning of a failing build without enforcement enabled may still permit merges: verify actual enforcement rather than assuming.

To prevent bypassing checks via local merge and push to `main`, restrict **direct pushes** to protected branches. When release-tag permissions are needed, design dedicated operational controls for tags rather than assuming branch restrictions on `main` automatically guard `refs/tags/*`.

## 13. Scenarios Requiring Action

### 13.1. Hotfix Reached Production Yet `develop` Still Lacks It

**Symptom:** Version `v2.4.1` fixed the timeout bug, yet the development branch still holds old code.

**Resolution:** Open a backport/forward-port PR bringing the fix to `develop` and active release branches; re-run bug reproduction tests on each line. Link all PRs to OPS-58. If the fix arrived another way, compare **behavior and diffs** to avoid duplicate patches.

### 13.2. Tag Created Before the Hotfix Merged

**Symptom:** `v2.4.1` points to the commit before the fix while the hotfix PR is still open.

**Resolution:** Do not publish/deploy that tag. Identify who created it, whether any job consumed it, and its usage state. Per organizational release process, choose a **new unused version name** or a controlled correction plan; avoid silently force-moving a tag already consumed.

### 13.3. Tag Pipeline Runs Green While PR Checks Stay Red

**Possible cause:** The tag was pushed independently of PR check completion; `tags` pipelines differ from `pull-requests` pipelines. A passing tag build also does not mean reviewers approved.

**Resolution:** Verify the tagged commit SHA, PR merge state, and corresponding builds/tests; design workflows so tags are created only after release gates pass. Never infer from one green pipeline that all quality gates were satisfied.

### 13.4. Hotfix Branched from a `main` Holding Unreleased Features

**Risk:** The patch could ship unauthorized changes to production.

**Resolution:** Identify the SHA/tag actually running in production, branch the fix from that point if needed, and plan integration into active branches. Inspect the diff from the prior production tag to the commit planned for deployment; if non-patch changes appear, halt release until the commit set is isolated.

### 13.5. Hotfix PR Has Conflicts or Parallel Changes

**Resolution:** Run `git fetch`, compare branches/tags, and resolve conflicts on the hotfix or backport branch per team guidelines. After resolving, re-run tests, push the branch, and get re-review if policy requires. Never use `git push --force` on shared branches to dodge conflicts.

### 13.6. New Bug Discovered Immediately After Release

Tag `v2.4.1` remains evidence of the released code. Teams can roll back via the deployment system or open a revert/patch PR, then tag the subsequent version if re-releasing. Bitbucket supports **Revert pull request** in some cases; under squash/fast-forward strategies, UI revert may have limitations, requiring inspection of history and manual Git revert. Never rewrite `main` history or delete release tags to hide incidents.

## 14. Practice Exercise: Production Breaks While a Feature Is Under Review

**Context:** Private lab repo `engineering-demo/commerce-api` has `main` at version `v2.4.0` and `develop` holding features in progress. QA expects release `v2.5.0` soon. While PR `feature/APP-317-search` is unmerged, a simulated system reports a timeout incident needing hotfix OPS-58. Execute this practice only on a **lab repository**, never deploying to real production.

### Part A — Feature

1. Verify the SHA of `origin/develop` and create `feature/APP-317-search` from it.
2. Edit a small test/doc file, commit, push, and open a PR into `develop`.
3. Record source/destination, reviewers, and Pipelines/merge checks status.
4. Leave the PR open while simulating the hotfix.

### Part B — Hotfix

1. Confirm tag `v2.4.0` and simulated production SHA; pick the right base for the hotfix.
2. Create `hotfix/OPS-58-timeout`, add a sample fix/test, and open a PR into `main` or designated production line.
3. Have a reviewer inspect diff, tests, and merge checks, then an authorized user merges the PR.
4. Identify the **latest commit on `main`** and confirm no APP-317 files entered the hotfix.

### Part C — Release Tag and Sync

1. Confirm `v2.4.1` does not exist yet, create an **annotated tag** on the exact release commit, and push **one tag** to remote.
2. View `v2.4.1` on Bitbucket, verify commit SHA, and compare `v2.4.0..v2.4.1`.
3. Bring the OPS-58 fix to `develop` via PR (or cherry-pick onto a backport branch if direct diff is unsuitable), then verify tests.
4. If `release/2.5.0` exists, check whether it has the fix and open a sync PR if needed.
5. Note the significance of Pipelines and webhook results; do not trigger production deployment.

### Report Template

~~~text
Workspace / Repository: ...
Production branch: ...
Development branch: ...
Feature branch: ...
Feature PR: source -> destination / status: ...
Hotfix branch and base SHA: ...
Hotfix PR: source -> destination / status: ...
Approved release commit: ...
Release tag and commit SHA: ...
Local and remote tag match: Yes / No
Compared before/after tags: Yes / No
Branches receiving hotfix: main / develop / release/... / ...
Backport PR and test result: ...
Merge checks and Pipelines: ...
Release approver: ...
Issues and rollback plan: ...
~~~

### Evaluation Criteria

| Criterion | Passing when |
| --- | --- |
| **Stream isolation** | Feature is not dragged into production hotfix; PRs select right source/destination. |
| **Starting point** | Hotfix starts from verified production commit rather than assuming `main` always matches deployment. |
| **Quality control** | PR has reviewers, tests, and merge checks per repo policy. |
| **Fix synchronization** | `develop` and needed release branches receive OPS-58 fix without duplicate application. |
| **Tag on right commit** | Annotated tag `v2.4.1` points to the exact release commit, is pushed individually, and can be compared. |
| **Traceability** | Links issue/PR/tag/SHA/build and records simulated deploy status. |
| **Safety** | No force-push/tag rewrite, no exposed secrets, and no accidental production deploy. |

## 15. Key Takeaways

- **Feature branches** isolate incomplete work; **hotfix branches** handle incidents from production code; **release tags** pin exact commit milestones.
- Never rely solely on the name `main` to identify what runs in production: cross-check **tags, SHAs, and actual deployment records**.
- Under Gitflow, a hotfix must enter the **production line** and return to **`develop`/active release branches** via reviewed PRs.
- Create annotated tags **after merging/approving the release**, check the SHA before pushing, and avoid moving published tags.
- Branching models assist naming; **branch restrictions, merge checks, and Pipelines** carry out appropriate controls across the release process.
- Tag-triggered pipelines do not by themselves prove a successful release; record **artifacts, deployment, tests, approvals, and rollback plans**.

## Official References

- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/)
- [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/)
- [Atlassian — Create and push a branch](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Atlassian — Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/)
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Atlassian — Repository tags](https://support.atlassian.com/bitbucket-cloud/docs/repository-tags/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Git — git-tag reference](https://git-scm.com/docs/git-tag)
