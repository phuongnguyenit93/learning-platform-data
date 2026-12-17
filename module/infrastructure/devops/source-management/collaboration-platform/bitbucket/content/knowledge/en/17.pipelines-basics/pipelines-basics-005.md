# Triggering Pipelines for Pull Requests and Avoiding Unnecessary Duplicate Runs

## 1. Objectives and Context

In **Bitbucket Cloud**, each time a team member opens or updates a **pull request (PR)**, the team typically wants to run lint, unit tests, security scans, and mergeability checks against the destination branch. **Bitbucket Pipelines** automates these tasks according to `bitbucket-pipelines.yml` at the repository root. However, if the same set of checks is declared in `default`, `branches`, and `pull-requests`, a single push to a branch with an active PR can spawn **multiple nearly identical pipeline runs**.

Duplicate runs increase build minutes, resource wait times, build statuses, and notifications; reviewers also struggle to tell which result truly applies to the current commit. Conversely, over-optimizing can leave PRs without required pre-merge tests. This lesson belongs to the **Pipelines Basics** chapter of the Bitbucket collaboration module, focusing on choosing **the right timing, the right event, and the right scope** to run CI without weakening reviews, merge checks, or security.

After this lesson, you will be able to:

1. Distinguish `default`, `branches`, `pull-requests`, `tags`, `custom`, and the `triggers` mechanism.
2. Explain why a PR pipeline can run **alongside** a `default` or `branches` pipeline.
3. Configure PR CI and a dedicated pipeline for `main` to reduce duplicate testing.
4. Use source branch globs and filter destination branches in the right context.
5. Use `changesets.includePaths`/`excludePaths` to skip unrelated steps without confusing that with preventing pipeline run creation.
6. Know when to use manual pipelines, `[skip ci]`, and expression-based triggers.
7. Verify that PR pipelines inspect a simulated merge tree, and understand fork/runner/secret limitations.
8. Diagnose duplicate runs, missing runs, skipped steps, and build statuses not belonging to the current commit.
9. Practice before-and-after on a lab repository and report using run IDs, SHAs, logs, and merge check verification.

> **Scope:** Bitbucket **Cloud** at https://bitbucket.org, not Bitbucket Data Center. Repository, branch, and PR names below are hypothetical examples; YAML samples are **separate options** and should not all be merged into one file without clear trigger design.

## 2. Understanding Pipelines and Start Condition Types

### 2.1. Pipeline, Run, Step, and Selector

- **Pipeline**: CI/CD workflow described in YAML.
- **Run**: an execution instance with its own build number, commit, status, and logs.
- **Step**: a group of commands with an execution environment that can run or be skipped conditionally.
- **Selector**: start rule, such as pushing to a branch or creating/updating a PR.
- **Build status**: result attached to a commit/PR; usable by merge checks if configured.

| YAML Key | When Evaluated? | Usage Example |
| --- | --- | --- |
| `default` | Push to a branch **not matching a specific `branches` selector**. | Checks for branches lacking a dedicated rule. |
| `branches` | Push to a branch with a matching name/glob. | `main`, `release/*`, `feature/*`. |
| `pull-requests` | PR created/updated whose **source branch** matches pattern. | `'**'`, `'feature/*'`. |
| `tags` | Push/create a Git tag matching pattern. | Validating or packaging releases. |
| `custom` | Run manually/on schedule, or invoked by `triggers`. | Deep scans, audits, specialized reports. |
| `triggers` | Event-conditioned mechanism at **YAML root**, with rules and expressions. | Only create runs when PR targets `main`. |

**Key takeaway:** In the traditional selector system, `default` and `branches` select pipelines for **branch pushes**. `pull-requests` serves **separate PR events**. A branch matching `branches` **does not exclude** a PR run from matching too; thus, pushing to a branch with a PR can still produce **two pipeline runs**.

### 2.2. Diagram of the Two Event Streams

~~~mermaid
flowchart TD
    PUSH["Push commit to feature/APP-317"] --> BE["Branch push event"]
    PUSH --> PE{"Does source have a matching PR?"}
    BE --> BS{"Does branches match?"}
    BS -- "Yes" --> BR["Run from branches"]
    BS -- "No" --> DF{"Is default defined?"}
    DF -- "Yes" --> DR["Run from default"]
    PE -- "Yes" --> PR["Run from pull-requests"]
    PE -- "No" --> N["No PR run"]
    BR --> O["Can coexist"]
    DR --> O
    PR --> O
~~~

This is not necessarily a system bug or a webhook firing twice. To fix it, identify **which selector chose each run**, rather than just stopping one run and assuming the issue is solved.

### 2.3. PR Pipelines Have a Different Context from Branch Pipelines

Per Atlassian, a `pull-requests` pipeline **simulates merging the destination branch into the working branch before running scripts**. It can catch integration bugs that testing the source branch alone misses.

Commonly relevant variables:

| Variable | Meaning | Notes |
| --- | --- | --- |
| `BITBUCKET_COMMIT` | Commit that triggered the pipeline. | Not necessarily identical to working HEAD in a PR run. |
| `BITBUCKET_PR_ID` | PR ID. | PR pipelines / matching contexts only. |
| `BITBUCKET_PR_DESTINATION_BRANCH` | PR destination branch. | Used when filtering PRs targeting `main`. |
| `BITBUCKET_PR_DESTINATION_COMMIT` | Destination SHA in the PR build context. | Used to trace integration results. |
| `BITBUCKET_PIPELINE_UUID` | Run identifier. | Useful for deduplicating logs/webhooks. |
| `BITBUCKET_BRANCH` | Branch name in branch pipelines. | Do not rely on it across all pipeline types. |

`git rev-parse HEAD` inside the job reflects the Git tree **being executed by the script**; it can differ from `BITBUCKET_COMMIT` during a simulated merge. If merging raises a conflict, the PR pipeline may **stop before scripts execute**; this requires resolving the conflict, not treating tests as passed.

**PRs from forks:** Per Bitbucket Cloud documentation, pull requests from forked repositories **do not automatically trigger `pull-requests` pipelines** under this mechanism. Never use tokens/runners holding production secrets to automatically execute untrusted fork code just to get a green checkmark.

Sources: [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/), [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 3. Two Configurations That Commonly Cause Duplicate Pipeline Runs

### 3.1. `default` Plus `pull-requests`

Suppose a lab repository has a non-empty `README.md`:

~~~yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Generic tests after branch push
        script:
          - test -s README.md
          - echo "Generic checks"

  pull-requests:
    '**':
      - step:
          name: Checks for PR
          script:
            - test -s README.md
            - echo "Generic checks"
~~~

**Sequence of events:**

1. Push to `feature/APP-317-search` before opening a PR: `default` may run.
2. Create a PR from feature to `main`: `pull-requests` runs.
3. Push a new commit to the source branch while the PR is **Open**: `default` runs for the **branch push** and `pull-requests` runs for the **PR update**. Both runs execute `test -s README.md`.

`default` and `branches` do not run simultaneously for the same branch push: if a specific `branches` selector matches, `default` is skipped for that push. However, a **branch-specific pipeline** can still run alongside a PR pipeline.

### 3.2. `branches.feature/*` Plus `pull-requests.feature/*`

~~~yaml
image: atlassian/default-image:5

pipelines:
  branches:
    'feature/*':
      - step:
          name: Feature branch tests
          script:
            - test -s README.md
  pull-requests:
    'feature/*':
      - step:
          name: Feature PR tests
          script:
            - test -s README.md
~~~

When source `feature/APP-317-search` has a PR, both selectors can trigger runs. These are **two independent trigger mechanisms**, not the system accidentally firing the same selector twice.

### 3.3. Distinguishing Redundancy from Intentional Multi-Check Setups

| Scenario | Is It Wasteful? | Explanation |
| --- | --- | --- |
| Default and PR run the exact same unit tests on a source with an open PR | **Often redundant**. | Same verification responsibility, extra build minutes. |
| Branch step runs fast lint, PR step runs integration tests | **Not necessarily**. | Two distinct objectives. |
| Pre-merge PR pipeline and post-merge `main` branch pipeline | **Usually reasonable**. | Different timing, code/commit, and goals. |
| Two steps inside one PR run: lint then unit tests | **Not two runs**. | Multiple stages of a single pipeline. |
| Automatic PR run plus user-initiated rerun | **May be necessary**. | Check rerun reason, commit, and timestamp. |
| Single event matches both `triggers` and `pull-requests` | **Needs review**. | `triggers` is an additive mechanism. |

Do not remove PR validation solely because a branch build was green: the PR build still adds value by **verifying the simulated merge result**.

## 4. Configuration A: PR CI and Dedicated `main` Branch Checks

This is a simple configuration when a team only needs automated CI **when a PR exists**, plus a verification pass **after merging into `main`**.

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate pull request
          script:
            - echo "PR = $BITBUCKET_PR_ID"
            - echo "Trigger commit = $BITBUCKET_COMMIT"
            - echo "Destination = $BITBUCKET_PR_DESTINATION_BRANCH"
            - echo "Destination SHA = $BITBUCKET_PR_DESTINATION_COMMIT"
            - echo "Working HEAD = $(git rev-parse HEAD)"
            - test -s README.md

  branches:
    main:
      - step:
          name: Verify integrated main
          script:
            - echo "Main commit = $BITBUCKET_COMMIT"
            - test -s README.md
~~~

**Prerequisites:** Pipelines enabled, `bitbucket-pipelines.yml` at the **repository root**, non-empty `README.md` exists, image has Git/shell. This is a smoke test illustrating triggers, **not real application tests**.

| Event | Expected Automatic Run in Configuration A |
| --- | --- |
| Push to `feature/APP-317-search` before opening a PR | **None** — no matching automatic selector. |
| Create PR from feature into `main` | **One PR run**. |
| Push new commit to source with an existing PR | **One PR run**; no feature/default pipeline. |
| Merge PR into `main` creating a new commit on `main` | **One `main` branch run**. |
| Push to `experimental` without a PR | **No** automatic run. |
| Direct push to `main` if user has permissions | One branch run; branch restrictions should control pushes. |

Predictions apply **solely to the selectors in the example**. If other `triggers`, manual runs, schedules, or external CI exist, total jobs may be higher.

**Trade-off:** No automatic CI feedback on feature branches **prior to opening a PR**. This is not the optimal choice for every team.

### 4.1. Replacing Smoke Checks with Real Tests

For a Node.js application **with `package-lock.json` and matching scripts**, a standalone example:

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Lint and unit tests
          script:
            - npm ci
            - npm run lint
            - npm test

  branches:
    main:
      - step:
          name: Build integrated main
          script:
            - npm ci
            - npm run build
~~~

Only run `npm run lint`/`npm run build` if the repo defines those scripts. For real projects, pin approved images, manage dependencies/caches, and never tie production deployment to simple PR tests.

## 5. Configuration B: Keeping Early CI Without Repeating Heavy Tests

A team may want developers to receive feedback immediately on every push **before opening a PR**. In that case, accepting two runs after a PR opens is fine, while **splitting responsibilities** so the exact same suite does not run twice.

~~~yaml
image: atlassian/default-image:5

pipelines:
  branches:
    'feature/*':
      - step:
          name: Fast feature smoke
          script:
            - test -s README.md
            - echo "Fast checks only"

    main:
      - step:
          name: Main verification
          script:
            - test -s README.md

  pull-requests:
    '**':
      - step:
          name: PR integration checks
          script:
            - echo "Run full project tests on PR merge context"
            - test -s README.md
~~~

In the simple example, `test -s README.md` serves as a placeholder; in practice, replace **feature smoke** with fast lint/type-checking, and **PR checks** with full integration tests, avoiding duplicating the exact same suite.

### 5.1. Splitting Work by Phase

| Phase | Reasonable Checks | Avoid |
| --- | --- | --- |
| Feature before PR | Lint, formatting, type-checking, or very fast tests. | Running heavy scanners unnecessarily on every commit. |
| PR Open/update | Unit/integration/security/contract tests as needed, merge result verification. | Repeating the exact test suite already run on the branch without added benefit. |
| Post-merge on main | Build artifacts, verify integrated source, release checks. | Equating "PR passed" with "main artifact built". |
| Tag/release | Version/artifact/deployment checks when approved. | Letting unmerged PRs access production secrets. |

**Limitation:** `default` does not automatically know whether a branch already has a PR. Changing `branches.feature/*` to `default` **does not** avoid overlapping with `pull-requests`. A script querying the PR API and running `exit 0` may skip heavy commands, yet a pipeline run is still created, consuming resources and risking a **misleading green status** for steps that did not execute.

## 6. `pull-requests` Globs Match the **Source Branch**

Example:

~~~yaml
pipelines:
  pull-requests:
    'feature/*':
      - step:
          script:
            - echo "Source branch matches feature/*"
~~~

The `'feature/*'` selector applies to the **source branch**. A PR from `bugfix/APP-318` targeting `main` does **not** match this rule simply because it targets `main`.

In Bitbucket globs, `*` typically matches characters within one segment without crossing `/`, while `**` can match across segments. A name like `feature/team/APP-317` may need `'feature/**'` instead of `'feature/*'`. Test against your team's actual branch naming convention. Wrap patterns containing `*` in **quotes** so YAML does not misparse them.

### 6.1. Filtering by Destination Branch with Step `condition.state`

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Check PR targeting main
          condition:
            state: BITBUCKET_PR_DESTINATION_BRANCH == "main"
          script:
            - echo "Run when destination is main"
            - test -s README.md
~~~

**Important distinction:** With `'**'`, a PR pipeline run can still be **created** for many PRs; `condition.state` only decides **whether the step executes or is skipped**. If all steps are skipped, reviewers must not treat the PR as having passed full integration tests.

Inside a PR pipeline, use `BITBUCKET_PR_DESTINATION_BRANCH` to filter the destination. `BITBUCKET_BRANCH` belongs to branch context; do not mistake it for the PR destination branch.

Sources: [Atlassian — Trigger pipelines on PR to destination branch](https://support.atlassian.com/bitbucket-cloud/kb/trigger-pipelines-on-pull-request-to-destination-branch/), [Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/).

## 7. `changesets`: Skipping Unrelated Steps

In a monorepo containing backend, frontend, and documentation, not every test suite needs to run for every change. The `changesets` condition lets you **skip steps or stages** based on changed files.

### 7.1. `includePaths`

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Required baseline (always)
          script:
            - test -s README.md

      - step:
          name: Documentation checks
          condition:
            changesets:
              includePaths:
                - "docs/**"
                - "README.md"
          script:
            - echo "Run docs lint or link checker here"

      - step:
          name: Backend tests
          condition:
            changesets:
              includePaths:
                - "backend/**"
                - "shared/**"
          script:
            - echo "Run backend test suite here"
~~~

Baseline always runs; the docs step runs only when documentation changes match the pattern; the backend step runs only when matching code changes. `echo` commands are placeholders; replace them with real checks during implementation.

### 7.2. `excludePaths`

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Baseline
          script:
            - test -s README.md

      - step:
          name: App tests unless only docs changed
          condition:
            changesets:
              excludePaths:
                - "docs/**"
                - "README.md"
          script:
            - echo "Application checks"
~~~

With `excludePaths`, the step runs when **at least one changed file falls outside** the excluded paths. If a PR modifies both `docs/guide.md` **and** `src/app.js`, the app step still runs. If only docs/README changed, the app step can be skipped.

### 7.3. Mandatory Limits to Remember

- A single `condition.changesets` uses **either `includePaths` or `excludePaths`**, never both at once.
- Per Atlassian, PR pipelines evaluate **commits belonging to the PR** when computing changesets; for branch/default pipelines, mainly the **last commit** is evaluated. Thus, the same glob may yield different outcomes.
- `changesets` **skips steps**, rather than necessarily **preventing pipeline run creation**. To avoid creating runs altogether, adjust selectors/triggers upstream.
- Skipping tests on docs-only PRs only makes sense when docs cannot affect the app, OpenAPI specs, generated sources, builds, or security/ops. Never skip critical tests merely because a path looks like documentation.
- If a merge check requires a successful build on the latest commit, understand that **a passing status does not automatically prove a skipped step actually ran**.

Sources: [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/), [Dynamic step conditions](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-step-conditions/).

## 8. Advanced: `triggers` Filtering Events **Before Running**

Bitbucket Cloud documentation currently includes a `triggers` mechanism at the **YAML root**. Unlike `condition.state` on a step, `triggers` can **create** runs only when event conditions evaluate true. It references pipelines defined under `pipelines.custom`.

### 8.1. Example PR Only Targeting `main`

~~~yaml
image: atlassian/default-image:5

pipelines:
  custom:
    pr-to-main:
      - step:
          name: Validate PR to main
          script:
            - echo "PR $BITBUCKET_PR_ID"
            - test -s README.md

  branches:
    main:
      - step:
          name: Verify main
          script:
            - test -s README.md

triggers:
  pullrequest-push:
    - condition: BITBUCKET_PR_DESTINATION_BRANCH == "main"
      pipelines:
        - pr-to-main
~~~

**Reading accurately:** `pullrequest-push` evaluates PR creation/update events per API context and invokes the custom pipeline if the destination is `main`. The `main` branch selector still runs when `main` is pushed after merging.

**Duplicate warning:** `triggers` is an **additive mechanism alongside traditional selectors**. If the file still has `pull-requests: '**'` running tests and you add `triggers.pullrequest-push`, a matching event can **launch both**. Rules under `triggers` can also invoke **multiple** custom pipelines, not inherently just one.

Before adopting:

1. Verify that your UI/repository and current documentation support this configuration under org policy.
2. Identify which traditional trigger will be **replaced**, rather than just adding a new rule.
3. Use a lab repository to create a PR to `main` and another to `develop` to compare expected vs. actual.
4. Confirm the custom pipeline invoked automatically by a trigger has appropriate permissions and context.
5. Use only when genuine event filtering is required; Configuration A is simpler for newer teams.

**Custom does not always mean manual-only:** `pipelines.custom` itself primarily serves manual/scheduled runs, yet `triggers` can **invoke a custom pipeline automatically** when rules match.

Source: [Atlassian — Pipeline start conditions: triggers](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/).

## 9. Manual/Custom Pipelines and `[skip ci]`

### 9.1. Custom for Infrequent Deep Checks

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Required PR smoke
          script:
            - test -s README.md

  custom:
    deep-audit:
      - step:
          name: Optional deep audit
          script:
            - echo "Use approved security checks here"
~~~

If `deep-audit` is **not** referenced by `triggers`, users with appropriate **Write permission** can run it from **Pipelines → Run pipeline**, or via the Branches/Commits menu depending on UI. Running a custom pipeline on a branch does not automatically supply full `BITBUCKET_PR_ID`/PR merge-result context like a `pull-requests` pipeline; do not treat a custom run on a branch as definitive proof of integration test results.

### 9.2. Manual Step vs. Custom Pipeline

~~~yaml
pipelines:
  pull-requests:
    '**':
      - step:
          name: Auto smoke
          script:
            - echo "First step automatic"
      - step:
          name: Optional manual check
          trigger: manual
          script:
            - echo "Run by authorized person"
~~~

A manual step or stage **cannot be the first element** of a pipeline; to make an **entire pipeline run manually**, use `custom`. Never turn required tests into manual steps and skip them just to make a PR look green. Manual stages/steps and artifacts have separate lifecycle limits.

### 9.3. `[skip ci]` Is Not a Safe Way to Avoid Duplicate Runs

Bitbucket allows placing exact `[skip ci]` or `[ci skip]` within the **first 200 characters of a commit message** to skip automatic builds for that commit.

~~~text
docs: regenerate an approved index [skip ci]
~~~

However:

- The latest commit may **lack a successful build status**.
- Merge checks requiring the latest build may **fail to pass**.
- Skipping security/integration tests is risky if the commit modifies real code.
- Manual pipelines can still run, though you must verify they target the **right SHA**, run the right tests, and hold proper permissions.
- Do not habitually inject `[skip ci]` into every documentation commit; docs might be built or deployed.

`[skip ci]` suits specific automated bot commits to avoid infinite loops when **processes and policies allow**, not as a default fix for "duplicate pipelines".

Sources: [Atlassian — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/), [Atlassian — How to skip CI](https://support.atlassian.com/bitbucket-cloud/kb/how-to-skip-triggering-an-automatic-pipeline-build-using-skip-ci-label/).

## 10. Freshness: Which Commit and Destination Was the PR Tested Against?

Example:

~~~text
               main: A --- C
                      \
               feature: B

Branch test on B: PASS
PR pipeline simulates merging B + C: FAIL or CONFLICT
~~~

When a reviewer inspects a PR:

1. Note the source SHA and destination SHA in the PR.
2. Open the pipeline run and identify `BITBUCKET_COMMIT` and, for PR pipelines, `BITBUCKET_PR_DESTINATION_COMMIT`.
3. Inspect logs of steps that actually executed; if a step is `SKIPPED`, do not count it as `PASSED`.
4. If a merge conflict halted the pipeline, resolve it on the source branch and re-run.
5. If the destination receives new commits after the build, consider re-testing integration status.
6. Check approvals, unresolved tasks, build status, and branch restrictions prior to merging.

**Do not confuse:**

- A green build on the source branch does not prove integration with the current destination.
- A green PR pipeline when destination was at `D1` is not necessarily sufficient once destination moves to `D2`.
- A pipeline run after PR merge on `main` is a different stage/commit, not automatically a duplicate.
- Code Insights reports and build statuses have separate data models; external CI must attach statuses to the **exact tested commit**.

**Merge checks:** Some Bitbucket Cloud configurations/plans treat checks as advisory warnings only; enforcement depends on actual plan features/options. To prevent direct pushes bypassing PRs, combine with branch restrictions. Never turn off checks just to reduce pipeline run counts.

Sources: [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/), [Merge checks](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

## 11. Security When PRs Automatically Trigger Pipelines

### 11.1. Untrusted Source Code

A PR from a fork or external contributor can introduce executable code into test scripts. If using a self-hosted runner with network access or secured variables holding production tokens, running that code can leak data. Never set up webhooks running every PR on privileged runners just to bypass fork PR pipeline limits.

| Risk | Mitigation |
| --- | --- |
| Tokens/API keys in YAML | Use secured variables/approved secret stores; never commit to Git. |
| Fork PR with untrusted code | Review/risk assessment before running with privileges; sandbox with no secrets. |
| Self-hosted runner | Restrict `runs-on`, network, filesystem, service accounts, and secrets. |
| Third-party tools/pipes | Review sources, pin versions/digests, and minimize required permissions. |
| Logs/artifacts/caches | Never print credentials/PII; control view access and retention. |
| Deployment | Never auto-deploy production from arbitrary PRs; enforce approval/environment policies. |
| External webhooks | Authenticate origin, prevent replay/duplicates, and store exact SHA/job IDs. |

### 11.2. Reducing Duplication Does Not Mean Granting Broad Permissions

If a runner fails to start due to missing labels, insufficient resources, or permissions, never "fix" it by pointing the job at a production runner or granting broader admin tokens. Instead, verify proper environment config, capacity, secret scopes, and bot permissions.

## 12. Observing Run Counts and Real Costs

### 12.1. Investigating in the Bitbucket UI

1. Open **Repository → Pipelines**.
2. Filter/compare runs around a push or PR update.
3. Record **build number, trigger/selector, branch, PR ID, commit SHA, timestamp, status, and duration**.
4. Open each run's logs: which steps executed, and which were skipped?
5. Inspect the YAML **at the commit that ran**, not just current YAML (which may have changed).
6. Open PR → Build statuses/merge checks, identifying which builds apply to the current source tip.
7. If Slack/email/webhooks send two alerts, compare **run IDs** to distinguish two runs from **two notifications for the same run**.

### 12.2. Illustrative Table

| Run | Selector | Input | Purpose | Decision |
| --- | --- | --- | --- | --- |
| `#201` | `default` after feature push | Commit `A` | Same unit tests as PR | Can drop if pre-PR CI is unnecessary. |
| `#202` | `pull-requests` of PR `#57` | `A` + destination at run time | Integration checks | Keep as PR quality gate. |
| `#203` | `branches.main` post-merge | Commit `M` | Verify `main` | Keep; distinct phase. |

**This is hypothetical data**, not an audited repository.

### 12.3. Metrics to Track

- Number of **runs per PR update** and selector source.
- **Build minutes** by step/run type; measure from real billing/usage data rather than guessing cost from run count.
- Time from push to **useful CI feedback**.
- Count of steps skipped properly vs. improperly.
- PRs missing **required builds** after optimization.
- Incidents where stale statuses were mistaken for current or essential tests were skipped.
- Integration defects caught post-merge.

The goal is eliminating **useless duplicate work**, not shrinking run numbers by dropping critical checks.

## 13. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| One push creates two pipeline runs | Branch/default and PR selectors both match. | Inspect YAML, adopt Configuration A or split roles via B. |
| Removed `default` yet still two runs | `branches.feature/*`, `triggers`, or another CI system. | Cross-check selectors/run IDs. |
| PR into `main` runs no tests | PR pattern matches **source**, not destination. | Use `'**'` with destination condition, or expression triggers. |
| `feature/team/APP-317` fails to match `feature/*` | Multi-level glob contains slashes. | Check `feature/**`, test with sample branch name. |
| Pipeline starts yet all steps skipped | `changesets` or `state` does not match. | Inspect step logs, patterns, and changed files. |
| Branch step skipped when pushing multiple commits | Branch/default changesets may only inspect the last commit. | Use PR pipelines when evaluating the whole PR. |
| App tests run even when editing docs | `excludePaths` runs whenever files outside the list change. | Inspect full PR diff and refine patterns. |
| No pipeline visible for new commit | Missing selector, `[skip ci]`, YAML error, event/limits. | Check YAML at commit, commit message, Pipelines UI. |
| PR from fork fails to trigger | Mechanism limit for PR Pipelines on forks. | Apply approved sandbox workflow; never expose secrets. |
| PR pipeline stops before testing | Conflict during simulated merge of destination. | Resolve conflicts on source branch, update, and re-verify. |
| `git HEAD` differs from `BITBUCKET_COMMIT` | PR working tree includes simulated merge. | Compare source/destination/working HEAD. |
| Pipeline green yet key tests skipped | Condition too broad or only smoke check ran. | Inspect logs per step; strengthen required gates. |
| `[skip ci]` used and merge check lacks successful build | Last commit skipped automatic CI. | Do not bypass; run legitimate checks per policy. |
| Manual step fails as first step | Manual steps/stages cannot be first. | Use `custom` for fully manual pipelines. |
| Destination filter still creates runs | `condition.state` only skips steps. | Use `triggers` if filtering before run creation is needed. |
| Adding `triggers` caused two runs | `triggers` is additive to selectors. | Remove overlapping rules or divide responsibilities. |
| Slack sends two identical alerts | Two subscriptions/webhooks, not necessarily two runs. | Compare pipeline/build IDs. |
| Pushing multiple commits creates no per-commit run | Pipelines typically triggers push HEAD, subject to limits. | Read KB on untriggered builds; do not expect one run per commit. |
| Runner fails to execute | Runner offline, wrong labels, insufficient capacity/permissions. | Inspect runner without opening production permissions. |
| Destination changed after green PR build | Old integration result is no longer sufficient. | Rerun/merge queue per policy. |

Source: [Atlassian — Why a build was not triggered](https://support.atlassian.com/bitbucket-cloud/kb/the-build-was-not-triggered-for-a-particular-commit/).

## 14. Practice Lab: From Two Runs Down to One Intentional Run

**Environment:** Private lab repository `training-team/pipelines-lab` with `main`, non-empty `README.md`, Bitbucket Pipelines enabled, and learner permissions to edit YAML/create PRs. Never use production repos or deployment secrets.

### Part A — Reproduce Duplicate Runs

1. On branch `feature/LAB-317-pr-ci`, add the `default` + `pull-requests` config from Section 3.1.
2. Push the branch before opening a PR; record the run from `default`.
3. Create a PR into `main`; record the run from `pull-requests`.
4. Add another harmless commit and push while the PR is Open.
5. Open Pipelines and record **run IDs, commit, selector, timestamp, and logs**; confirm two runs executed the exact same commands.
6. Distinguish two real runs from two Slack notifications about one run.

### Part B — Switch to Configuration A

1. Update YAML on the source branch per Section 4: **only `pull-requests` + `branches.main`**, no `default`.
2. Push the YAML change and inspect the PR run.
3. Push another commit; verify the expected **single PR run** from the example selectors.
4. If extra runs still appear, check `triggers`, manual/scheduled runs, or external CI.
5. Inspect logs to confirm smoke/tests still ran rather than relying solely on reduced run counts.

### Part C — Test `changesets`

1. Add a baseline step and a docs step with `includePaths` for `docs/**`/`README.md`.
2. Edit a code file in the lab repo and observe the docs step marked skipped.
3. Edit README/docs and confirm the docs step runs.
4. Test `excludePaths` with a docs-only PR and a PR changing both docs and code.
5. Explain **step skipped ≠ pipeline not started**.

### Part D — Filter by Destination Branch

1. If the lab has `develop`, create one PR to `main` and another to `develop` (within granted permissions).
2. Use `condition.state: BITBUCKET_PR_DESTINATION_BRANCH == "main"` on a step, recording expected vs. actual.
3. **Optional:** If supported, use `triggers.pullrequest-push` calling a custom pipeline only when destination is `main`.
4. Ensure you do not simultaneously leave `pull-requests: '**'` performing the same role.
5. If unable to enable a feature due to permissions, record `NOT RUN` rather than guessing results.

### Part E — Quality and Security Verification

1. Record source and destination SHAs; compare `BITBUCKET_COMMIT` with the PR pipeline's working HEAD.
2. Open PR build statuses/merge checks and verify appropriate tests on the current commit.
3. Discuss why `[skip ci]` can cause missing required builds; never use that label to bypass the lab.
4. Confirm YAML has no secrets and never allows fork PRs to execute on production-privileged runners.
5. Report before/after differences and one improvement proposal.

### Report Template

~~~text
Workspace / repository: ...
PR ID / source -> destination: ...
Baseline SHA and YAML: ...
Baseline Run IDs (selector/commit/status): ...
Cause of duplication: ...
Optimized YAML and SHA after change: ...
Optimized Run IDs (selector/commit/status): ...
Actual test: PASS / FAIL / NOT RUN
Changesets docs step: RUN / SKIPPED / NOT RUN
Branch/destination filtering: ...
Advanced triggers (if any): ...
Observed build minutes: ...
PR build statuses/merge checks: ...
Runner/secret/fork risks: ...
Remaining limitations and owner: ...
~~~

### Completion Criteria

| Criterion | Passed When |
| --- | --- |
| **Trigger semantics** | Accurately distinguishes default/branches/PR/custom and why two runs occur. |
| **Configuration** | PR pattern matches source; `main` branch has its own pipeline. |
| **Deduplication** | Run IDs demonstrate removal of redundant identical test runs. |
| **No loss of control** | Required tests still run; no false-green or `[skip ci]` bypasses. |
| **Changesets** | Understands include/exclude, PR vs. branch commit scope, and step skipping. |
| **Destination** | Uses the right PR destination variable without confusing source patterns. |
| **Security** | No production secrets granted to forks/untrusted code. |
| **Evidence** | Records expected/actual, SHA, logs, and honest `NOT RUN` reasons. |

## 15. Decision Rules Before Production Rollout

The team should answer:

| Question | Decision to Document |
| --- | --- |
| Is CI needed before opening a PR? | Branch fast-check or PR-only CI? |
| Which test suites are mandatory? | Which steps always run, and which can skip conditionally? |
| Which destination branches need integration tests? | All PRs or only `main`/release? |
| When should heavy scanners run? | Every PR update, by changed paths, or manual/scheduled? |
| What is needed post-merge? | `main` build, artifacts, release smoke, or deployment gates? |
| Are external CI and webhooks used? | Who manages status keys, revisions, retries, and dedup? |
| How are PRs from forks handled? | Sandbox, pre-review, no production secrets? |
| What happens when a pipeline is skipped/failed? | Who investigates and how do merge checks behave? |
| When branches or monorepo layout are renamed? | Who updates globs/changesets and re-tests the matrix? |

**Evaluate after one sprint:** Compare run counts/build minutes, PR feedback time, skipped tests, integration bugs, and missing required builds. Optimization succeeds only when it **cuts redundant work while preserving reliable quality evidence**.

## 16. Takeaways

- `pull-requests` can run **in addition to** `default` or `branches` on a source branch with an open PR: two runs are typically a configuration consequence, not a webhook error.
- `default` does not run when a specific `branches` rule matches the branch push, **but does not suppress PR pipelines**.
- Simple configuration to reduce duplication: **`pull-requests: '**'` for PRs + `branches.main` post-merge**, omitting `default`/feature checks when pre-PR feedback is unnecessary.
- For early feedback, use branch fast-checks with **a different scope** from PR integration tests.
- PR globs evaluate the **source branch**, not destination; filter destinations using `BITBUCKET_PR_DESTINATION_BRANCH` or appropriate `triggers`.
- `changesets` **skips steps**, whereas `triggers` can prevent run creation conditionally. `triggers` is **additive** to traditional selectors, so avoid overlap.
- `[skip ci]` and manual/custom runs are used purposefully and **never replace required builds, reviews, or merge checks**.
- PR pipelines simulate merging destination before scripts run, so working HEAD can differ from trigger commit; check source/destination SHAs and integration outcomes.
- Proper build deduplication must **preserve security, permissions, required tests, and evidence on the current commit**.

## Official References

- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Atlassian — Step options and changesets](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Atlassian — Dynamic step conditions](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-step-conditions/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Trigger pipelines on pull request to destination branch](https://support.atlassian.com/bitbucket-cloud/kb/trigger-pipelines-on-pull-request-to-destination-branch/)
- [Atlassian — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/)
- [Atlassian — How to skip CI](https://support.atlassian.com/bitbucket-cloud/kb/how-to-skip-triggering-an-automatic-pipeline-build-using-skip-ci-label/)
- [Atlassian — Why a pipeline was not triggered](https://support.atlassian.com/bitbucket-cloud/kb/the-build-was-not-triggered-for-a-particular-commit/)
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Deploy with pull requests](https://support.atlassian.com/bitbucket-cloud/docs/deploy-with-pull-requests/)
