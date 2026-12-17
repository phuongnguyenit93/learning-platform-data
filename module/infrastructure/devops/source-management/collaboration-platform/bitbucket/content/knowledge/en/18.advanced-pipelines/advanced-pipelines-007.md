# Controlling Execution Conditions, Manual Steps, and Failure Behavior

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, teams learn how to collaborate on Bitbucket using workspaces, Git repositories, permissions, branches, pull requests, code reviews, and merge checks. Once basic **Bitbucket Pipelines** automate builds and tests, teams typically face three challenges:

- Not every change needs every step: updating documentation should not require running the payment service's test suite.
- Certain actions like deep inspections or deployments need an **explicit confirmation checkpoint** rather than running automatically on every commit.
- When failures happen, some steps must **halt the pipeline**, some can **retry transient glitches**, and some are advisory and may allow continuation.

This lesson explains how to control **execution conditions (`condition`)**, **manual steps (`trigger: manual`, `custom`)**, and **failure behavior (`on-fail`, `after-script`, `final`, `fail-fast`)** in **Bitbucket Cloud Pipelines**.

After this lesson, you will be able to:

1. Distinguish **pipeline start triggers** from **step/stage execution conditions**.
2. Use `changesets.includePaths`, `changesets.excludePaths`, and `condition.state` to avoid running unnecessary steps.
3. Understand how changesets are evaluated differently in branch pipelines vs. pull-request pipelines.
4. Build safe manual steps, manual stages, and custom pipelines, knowing who can trigger them and their ordering restrictions.
5. Intentionally choose `on-fail: fail`, `retry`, or `ignore` without accidentally masking critical failures.
6. Use `after-script`, `BITBUCKET_EXIT_CODE`, `final`, and `fail-fast` for their intended purposes.
7. Correctly interpret **Skipped, Paused, Failed, and Successful** statuses and their relationship to PR merge checks.
8. Practice in a sandbox repository using `echo` and `test` without calling live deployment systems.

> **Scope:** Applies to **Bitbucket Cloud** and `bitbucket-pipelines.yml` at the repository root. Do not copy syntax to Bitbucket Data Center or other CI tools without verification. All repo, branch, team, variable, and URL names in this lesson are hypothetical.

## 1. Three Control Layers to Distinguish

An advanced pipeline involves at least three separate decision layers:

| Layer | Question | Common configuration | Outcome |
| --- | --- | --- | --- |
| **Start pipeline** | Which event creates a pipeline run? | `pipelines.default`, `branches`, `pull-requests`, `tags`, `custom`, `triggers` | Run created or not |
| **Execute step** | Within an active run, which steps/stages run? | `condition.changesets`, `condition.state`, `trigger: manual` | Step runs, **Skipped**, or waits for manual input |
| **Handle failure** | When an executed step fails, what should happen? | `on-fail`, `after-script`, `final`, `fail-fast` | Stop, retry, continue, or run cleanup |

Decision flow:

~~~mermaid
flowchart TD
    A["Push / PR / tag / manual action"] --> B{"Pipeline trigger matches?"}
    B -->|No| Z["No run created"]
    B -->|Yes| C["Pipeline run starts"]
    C --> D{"Step condition evaluates true?"}
    D -->|No| E["Step Skipped"]
    D -->|Yes| F{"trigger: manual?"}
    F -->|Yes| G["Paused / awaiting user with Write access"]
    G -->|Click Run| H["Execute script"]
    F -->|No| H
    H --> I{"Script succeeds?"}
    I -->|Yes| J["Step succeeds"]
    I -->|No| K{"on-fail strategy"}
    K -->|fail| L["Step Failed; blocks normal flow"]
    K -->|retry| M["Retry within limit"]
    K -->|ignore| N["Step Failed; pipeline continues"]
    M --> I
    J --> P["Next step / aggregate run"]
    E --> P
    N --> P
    L --> Q["after-script / final per scope"]
    P --> Q
~~~

**No run created** differs from **step Skipped**. If a step is skipped, never treat that as evidence that its tests ran and passed. Likewise, never assume a green pipeline proves every critical check actually ran—always verify conditional logic and team merge policies.

## 2. Preparing the Repository and Permissions

### 2.1. Prerequisites

To try the examples, prepare a **sandbox** repository in Bitbucket Cloud:

~~~text
Workspace: team-platform
Repository: advanced-ci-lab
Branch: feature/control-flow-lab
Paths:
  README.md
  services/orders/order.txt
  services/payments/payment.txt
  docs/overview.md
  bitbucket-pipelines.yml
~~~

You will need:

- Ability to create branches, commit, and push via Git or edit files in Bitbucket Source.
- **Write** permission on the sandbox repository to push commits and trigger manual pipelines.
- Appropriate permissions if Pipelines needs to be enabled under **Repository settings → Pipelines → Settings**.
- Available workspace Pipelines minutes for test runs.
- No deployment credentials, production tokens, webhooks, or self-hosted runners in these introductory exercises.

**The YAML file must sit at the repository root** on the Git revision being executed. If you edit YAML on a feature branch while running a pipeline on `main`, that run uses the older definition on `main`.

### 2.2. Working via PRs

`bitbucket-pipelines.yml` is executable code. A single YAML change can turn `echo` into commands accessing secrets, deploying, or deleting resources. Therefore:

1. Test on a dedicated branch.
2. Inspect the YAML diff before committing.
3. Use PRs for maintainer/DevOps peer review.
4. Keep branch restrictions and merge checks active on integration branches.
5. Never escalate token privileges or disable merge checks just to turn a pipeline green.

## 3. Pipeline Start Conditions: `default`, `branches`, `pull-requests`, `tags`, and `custom`

Keys under `pipelines` determine **when a run starts**:

| Configuration | Basic condition | Notes |
| --- | --- | --- |
| `default` | Push to a branch without a matching rule under `branches` | Does not run on tag pushes |
| `branches` | Push to a branch matching a name/glob | Matching branch config overrides `default` |
| `pull-requests` | PR created/updated matching source branch pattern | Can run **in addition to** default/branch pipelines |
| `tags` | Push creating a tag matching a pattern | Do not treat a tag alone as deployment proof |
| `custom` | Triggered manually or on a schedule | Does not run on normal pushes unless invoked by advanced `triggers` |
| `triggers` (advanced) | Event satisfies a conditional expression | Can launch multiple custom pipelines concurrently |

Example selecting pipelines by branch:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: General checks
        script:
          - test -s README.md

  branches:
    main:
      - step:
          name: Main checks
          script:
            - test -s README.md

    'feature/*':
      - step:
          name: Feature checks
          script:
            - test -s README.md

  pull-requests:
    '**':
      - step:
          name: Pull request checks
          script:
            - test -s README.md
~~~

Interpretation:

- Push to `main` → runs `branches.main` instead of `default`.
- Push to `feature/control-flow-lab` → matches `branches.'feature/*'`.
- Push to any other unmatched branch → falls back to `default`.
- Opening/updating a PR from `feature/control-flow-lab` → may trigger an **additional** PR pipeline alongside the branch pipeline.

**Common pitfall:** Traditional `pull-requests` filters match the **source branch**, not simply the destination branch name. PR pipelines merge the destination branch into the working tree before running; PRs from forks follow distinct trigger rules and must not be assumed to run identically to internal PRs.

### 3.1. Advanced `triggers` Is a Separate Mechanism

Bitbucket Cloud also supports a root-level `triggers` block using boolean event expressions. This mechanism is **additive** to traditional selectors rather than replacing them. If both match, multiple pipelines start and consume build minutes.

**Illustrative** example launching a `custom` pipeline when pushing to `main` with changes under `services/orders/`:

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    orders-safety-check:
      - step:
          name: Check orders
          script:
            - echo "Orders check for sandbox"
            - test -s README.md

triggers:
  repository-push:
    - condition: 'BITBUCKET_BRANCH == "main" && changesetInclude("services/orders/**")'
      pipelines:
        - orders-safety-check
~~~

Key points:

- `triggers.repository-push` handles push events; `condition` here is a **trigger expression**, not `step.condition`.
- Only pipelines **defined under `custom`** can be referenced by name under `triggers.*.pipelines`.
- Expressions support `==`, `!=`, `&&`, `||`, `!`, `glob(...)`, `changesetInclude(...)`, and `changesetExclude(...)` per documentation.
- If `default` or `branches.main` is also configured, both traditional selectors and `triggers` pipelines can execute.
- Avoid chaining pipeline/deployment completion events into self-triggering loops.

**Tip:** Master `default`, `branches`, and step conditions before adopting advanced `triggers`. Never deploy experimental event triggers on production repositories just to test syntax.

## 4. Step Conditions: Run Only When Relevant Files Change

### 4.1. `condition.changesets.includePaths`

In a multi-service repository (monorepo), the Orders step only needs to run if files under `services/orders/` changed:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Always verify README
        script:
          - test -s README.md

    - step:
        name: Orders-specific check
        condition:
          changesets:
            includePaths:
              - "services/orders/**"
        script:
          - echo "Orders files changed; run Orders checks"
          - test -f services/orders/order.txt
~~~

`includePaths` uses **glob patterns** relative to `$BITBUCKET_CLONE_DIR`. If no changed file matches, **the step is Skipped**, not Failed. If a file matches, the step runs and passes or fails based on its script outcome.

Never write local workstation absolute paths like `C:\project\services\orders\**`; patterns must be relative paths inside the repository.

### 4.2. `condition.changesets.excludePaths`

Inverse logic: run an important step whenever **at least one changed file lies outside** the ignorable paths. For example, skip technical checks if a commit **modifies only documentation**:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Check source unless docs-only
        condition:
          changesets:
            excludePaths:
              - "docs/**"
              - "*.md"
        script:
          - echo "Changes outside docs detected"
          - test -s README.md
~~~

Interpretation:

| Changed files in evaluated scope | Step result |
| --- | --- |
| Only `docs/overview.md` | **Skipped** |
| `docs/overview.md` and `services/orders/order.txt` | **Runs** |
| Only `services/orders/order.txt` | **Runs** |
| Only `README.md` | Skipped because `*.md` matches root Markdown files |

**Do not misread this:** `excludePaths` does not mean "skip if *any* docs file changed." The step still runs if **any single change falls outside** the exclusion list.

Within a single `changesets` block, choose **either `includePaths` or `excludePaths`**; do not try combining both as unverified AND/OR filters.

### 4.3. PR and Branch Pipelines Evaluate Changesets Differently

Crucial rule per Atlassian:

- In **`pull-requests` pipelines**, `changesets` evaluates **all commits** belonging to the PR.
- In other pipeline types, `changesets` normally evaluates **only the latest commit** of the pushed change.

Example:

~~~text
PR #28: feature/orders -> main

Commit A: edits services/orders/order.txt
Commit B: edits docs/overview.md

With includePaths: ["services/orders/**"]:
  pull-requests pipeline -> Orders step runs
  default/branches pipeline evaluating commit B -> Orders step may be Skipped
~~~

This explains why learners sometimes see a **branch pipeline turn green because a step was skipped**, while the PR pipeline runs the Orders test and catches a failure.

Never rely on `includePaths` to claim an entire branch was thoroughly tested. When pushing multiple commits, earlier changes may not appear in the last commit evaluated by non-PR pipelines. Design PR checks and merge checks to enforce mandatory tests.

### 4.4. A Skipped Step Does Not Mean Tested

You may see:

~~~text
Pipeline #301 — Successful
  Always verify README — Successful
  Orders-specific check — Skipped
~~~

The overall status may be green because every executed step passed. Yet **the Orders test never ran**. Before merging a PR touching Orders, reviewers must check why it was skipped: expected behavior, or a buggy glob/trigger?

## 5. Dynamic Conditions with Variables: `condition.state`

### 5.1. Conditional Expressions

`condition.state` evaluates a **boolean expression** when a step or stage is ready to run. For instance, enable extended checks when repository variable `RUN_EXTENDED_CHECKS` equals boolean `true`:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Basic check
        script:
          - test -s README.md

    - step:
        name: Optional extended check
        condition:
          state: RUN_EXTENDED_CHECKS == true
        script:
          - echo "Extended checks enabled"
          - test -s README.md
~~~

Before running, an authorized user must create **Repository variable** `RUN_EXTENDED_CHECKS` set to `true` or `false`, **unmarked as Secured** since it holds no secret. The variable expresses a non-sensitive execution toggle, not a token or password.

- Expression true → step runs.
- Expression false → step is Skipped.
- Expression **cannot be evaluated** (e.g., required variable missing) → the step may **Fail** rather than skip. Check Pipelines diagnostics.

### 5.2. Why Can't Secured Variables Be Used in Conditions?

Atlassian states `condition.state` supports Environment, Workspace, Repository, and Pipeline variables, **not secured variables or vault variables**. Never write:

~~~yaml
# DO NOT DO THIS: secrets cannot be evaluated in condition.state
condition:
  state: DEPLOY_API_TOKEN != ""
~~~

Instead, use a **non-sensitive flag** like `RUN_EXTENDED_CHECKS` to control whether the step runs. Once the step runs, actual credentials for work must come from secured variables or identity federation without printing to logs.

### 5.3. Combining File Changes and Variables

A step or stage can declare **both `changesets` and `state`**. Both must evaluate true; Bitbucket checks `changesets` first, then `state`:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Base check
        script:
          - test -s README.md

    - step:
        name: Orders extended check
        condition:
          changesets:
            includePaths:
              - "services/orders/**"
          state: RUN_EXTENDED_CHECKS == true
        script:
          - echo "Orders changed and extended checks are enabled"
          - test -f services/orders/order.txt
~~~

Decision table:

| Did Orders change in evaluated commits? | `RUN_EXTENDED_CHECKS` | Outcome |
| --- | --- | --- |
| No | true | Skipped |
| Yes | false | Skipped |
| Yes | true | Step runs |
| Yes | unset / unevaluable | May fail on condition evaluation |

**Limitation:** A non-sensitive flag is a configuration toggle, **not a deployment authorization control**. Anyone able to edit YAML or repository variables can alter the condition; never use `state` alone to replace deployment permissions or approvals.

### 5.4. When Are Conditions Evaluated?

- **Automatic steps:** evaluated when the step is **ready to start** (after the previous step finishes).
- **Manual steps with only `changesets`:** evaluated when the step becomes ready to wait for user input.
- **Manual steps with `state`:** the state condition is evaluated when the user clicks **Run/Deploy**.
- **Steps with `retry`:** conditions may be **re-evaluated on each retry**.

While a run sits waiting, variables or environment states can change before manual execution. Never rely solely on a condition snapshot from run creation; verify context when triggering.

## 6. Stage-Level Conditions

A **Stage** groups multiple steps and supports a stage-level condition to run or skip the whole group together.

Example:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Check README
        script:
          - test -s README.md

    - stage:
        name: Orders verification
        condition:
          changesets:
            includePaths:
              - "services/orders/**"
        steps:
          - step:
              name: Orders static check
              script:
                - echo "Static check for Orders"
                - test -f services/orders/order.txt

          - step:
              name: Orders contract check
              script:
                - echo "Contract check for Orders sandbox"
~~~

If the condition does not match, **neither the stage nor its steps execute**. When it matches, steps execute per stage rules. Stages are ideal when several steps share the same condition, avoiding repeating patterns on every step.

**Watch indentation:** stage-level `condition` sits directly under `stage` at the same level as `name`/`steps`; step-level `condition` sits under `step`.

## 7. Manual Steps: `trigger: manual`

### 7.1. What Is a Manual Step For?

Inside a pipeline with automatic steps, you can insert a checkpoint **waiting for an authorized user to click Run**, such as:

- Expensive deep inspections.
- Support-mode log collection.
- Manual confirmation before actions with external side effects.
- Approved re-verification steps in a sandbox.

In this lesson, manual steps run only `echo`/`test` and perform **no deployments**.

### 7.2. Pipeline Example with a Manual Step

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Automatic validation
        script:
          - echo "Running required checks"
          - test -s README.md

    - step:
        name: Manual sandbox verification
        trigger: manual
        script:
          - echo "Manual check approved by a team member"
          - test -s README.md
~~~

Walkthrough:

1. Upon push, **Automatic validation** executes.
2. If it succeeds, the pipeline reaches **Manual sandbox verification** and pauses.
3. A user with **Write** permission on the repo opens Pipelines, views the run, and clicks Run on the manual step.
4. The manual step runs its script and the pipeline continues per config.
5. Without clicking Run, the manual portion **never completes on its own**.

### 7.3. Mandatory Rules for Manual Steps and Stages

Per Atlassian, manual steps and manual stages:

- **Cannot be the first step/stage** of a pipeline. If the whole pipeline should start manually, use **`pipelines.custom`**.
- Must execute **in order**; you cannot skip a middle manual step/stage to run later steps.
- Can be triggered only after **the preceding step/stage has succeeded**.
- Require **Write permission** on the repository to trigger from the Pipelines UI.
- If dependent on upstream artifacts, note artifacts expire after **14 days**; once expired, the manual step/stage can no longer run using those artifacts.

**Do not confuse:** A manual step is not a PR reviewer approval. Anyone with Write access clicking Run may not be an authorized release approver. Controlling staging/production requires **deployment permissions, security checks, and approvals**, not merely `trigger: manual`.

### 7.4. Invalid Example: Manual Step First

~~~yaml
# INVALID: manual step cannot be the first step of default pipeline
pipelines:
  default:
    - step:
        name: Incorrect first step
        trigger: manual
        script:
          - echo "This cannot be the first step"
~~~

To make an entire pipeline run only on demand, use a **custom pipeline** (section 9).

## 8. Manual Stage for Multiple Consecutive Steps

When several steps share a single go/no-go decision, set `stage.trigger: manual` so a user activates the entire group at once:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Automatic precheck
        script:
          - test -s README.md

    - stage:
        name: Manual QA review rehearsal
        trigger: manual
        steps:
          - step:
              name: Validate Orders fixture
              script:
                - test -f services/orders/order.txt

          - step:
              name: Print QA summary
              script:
                - echo "QA rehearsal completed"
~~~

Benefit: a single checkpoint guards the QA group instead of requiring manual clicks on every individual step.

Constraints match manual steps: cannot be first, cannot skip failed predecessors, and requires Write permission. Turning a stage into a `deployment` stage involves environment permissions and policies—**never convert a sandbox example into a production deployment merely by adding secret variables**.

## 9. Custom Pipelines: On-Demand Workflows

### 9.1. How They Differ from Manual Steps

| Concept | Mechanism | When is a run created? |
| --- | --- | --- |
| `step.trigger: manual` | One step inside an **already started run** pauses for Run | Run already started via another trigger |
| `stage.trigger: manual` | A group of steps inside a started run pauses for Run | Run already started |
| `pipelines.custom` | A **standalone pipeline** not triggered by ordinary pushes | User chooses Run pipeline or schedule; may also be invoked by advanced `triggers` |
| `triggers` | Evaluates events and expressions to launch custom pipelines | When an advanced rule matches |

### 9.2. Safe Custom Pipeline Example

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    inspect-sandbox:
      - step:
          name: On-demand inspection
          script:
            - echo "On-demand inspection only"
            - test -s README.md
~~~

How to run:

1. Open **Repository → Pipelines → Run pipeline**.
2. Select the branch containing this YAML.
3. Choose **inspect-sandbox** from the custom pipelines dropdown.
4. Confirm the branch/commit and click **Run**.
5. Open the run to view logs and status.

You can also trigger from **Branches → (…) menu → Run pipeline for a branch** or **Commits → select commit → Run pipeline**. Triggering requires Write permission. Manual runs still consume build minutes and can touch secrets if the YAML configures sensitive steps.

### 9.3. Runtime Input Variables on Custom Pipelines

Custom pipelines can declare input variables for the user to choose at launch time, e.g., restricting to two non-sensitive modes:

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    inspect-sandbox:
      - variables:
          - name: CHECK_MODE
            default: "quick"
            allowed-values:
              - "quick"
              - "full"
      - step:
          name: Report selected mode
          script:
            - echo "Selected mode is $CHECK_MODE"
            - test -s README.md
~~~

`allowed-values` helps prevent typos, **not enforce security boundaries**. Never define inputs for tokens or passwords and `echo` them to logs. For real deployments, enforce environment permissions, secured variables/OIDC, and policy-backed approvals.

## 10. When Steps Fail: `on-fail`

### 10.1. Three Strategies

`on-fail` configures handling **after a step actually runs and fails**:

| Strategy | Behavior | Appropriate for |
| --- | --- | --- |
| `strategy: fail` | Failing step stops normal downstream flow and marks pipeline Failed | Unit tests, security checks, mandatory builds |
| `strategy: retry` | Automatically re-runs the step up to a limit | Transient network/infra glitches that are safe to retry |
| `strategy: ignore` | Step still displays **Failed**, yet does not fail the overall pipeline; later steps proceed | Advisory metrics or non-blocking checks |

**Default is `fail`** when `on-fail` is omitted. Never set `ignore` on tests or security scans required by security policy.

### 10.2. `fail` Example — Mandatory Check

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Required README validation
        on-fail:
          strategy: fail
        script:
          - test -s README.md

    - step:
        name: Next required check
        script:
          - echo "Only runs after previous required step passes"
~~~

If `README.md` is missing or empty, the first step fails and the next step **does not run on the normal path**. Since `strategy: fail` is the default, you can omit the `on-fail` block to keep YAML concise.

### 10.3. `retry` Example — Up to Two Retries

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Retryable sandbox check
        on-fail:
          strategy: retry
          maxRetryCount: 2
        script:
          - echo "Retry example without external side effects"
          - test -s README.md
~~~

`maxRetryCount` accepts an integer **from 1 to 10**, defaulting to **1** if omitted. With `maxRetryCount: 2`, the step can retry up to **two times after the initial failure**.

Use retry only when failures may be **transient** and the step is **idempotent** (rerunning produces no harmful side effects), such as:

- Intermittent registry or network errors during dependency download.
- Transient runner errors on read-only tasks.
- Waiting for a test service to stabilize with bounded timeouts and diagnostics.

**Never blindly retry:** database migrations, payment/email notifications, duplicate artifact publishing, cloud resource creation, or non-idempotent deployments.

Running `test -s README.md` on a missing file is deterministic: retrying repeats the same failure and wastes build minutes without fixing anything.

### 10.4. `ignore` Example — Advisory Check

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Advisory lint simulation
        on-fail:
          strategy: ignore
        script:
          - echo "This advisory step intentionally returns failure"
          - exit 1

    - step:
        name: Required README check
        script:
          - test -s README.md
~~~

Expected result:

~~~text
Advisory lint simulation — Failed
Required README check — Successful
Pipeline overall — may report Successful
~~~

**Critical warning:** `on-fail: ignore` does not turn a failed step into a passing step. It only ignores the failure when **aggregating overall pipeline status**. Reviewers must inspect individual step statuses; a merge check requiring only a "successful pipeline" may **miss** ignored failures. Never use this mode to bypass merge checks or let failing security tests into protected branches.

### 10.5. Scope and Limits of `on-fail`

- Configurable on `step`, `parallel`, or `stage` per documentation.
- **Cannot be used on deployment steps/stages.** Deployment statuses and environment controls must be respected rather than ignored.
- In a `parallel` group using `fail-fast`, only `fail` is compatible with fail-fast; `ignore` and `retry` are disallowed if `fail-fast` is enabled on the same step or any sibling step in the group.
- Step conditions may be **re-evaluated** before each retry.
- Automatic retry differs from manual **Rerun failed steps** or **Rerun entire pipeline** actions on the results page.

## 11. Parallel Execution: `fail-fast`

### 11.1. Problem and Behavior

With `parallel`, multiple steps start around the same time. If one fails, you can either:

- Let remaining steps finish to collect complete logs and test reports.
- Abort remaining steps early to save wall time and build minutes.

`fail-fast` implements the second choice:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - parallel:
        fail-fast: true
        steps:
          - step:
              name: Unit tests
              script:
                - test -s README.md

          - step:
              name: Contract tests
              script:
                - test -f services/orders/order.txt
~~~

If one step fails, `fail-fast: true` terminates the parallel group instead of waiting for siblings to finish. This is a **failure-handling optimization**, not self-healing, and does not mark the pipeline successful.

### 11.2. Comparison with `on-fail`

| Need | Mechanism to choose |
| --- | --- |
| Failure must stop pipeline | `on-fail: fail` or default |
| Failure is transient and safe to repeat | `on-fail: retry` |
| Failure is strictly advisory and approved to continue | `on-fail: ignore`, with explicit approval |
| Any parallel failure aborts the group early | `fail-fast: true` |
| Collect complete results from every parallel branch | Leave `fail-fast` off or set `false` |

**Never mix `fail-fast` with `on-fail: retry/ignore` in the same parallel group**, as they are incompatible per product rules. Do not configure a group to simultaneously "ignore errors" and "abort everything on error."

## 12. `after-script` and `BITBUCKET_EXIT_CODE`

### 12.1. Always Runs After the Step's Own `script`

`after-script` holds commands executing **after `script` in the same step**, whether `script` succeeded or failed. Suitable for:

- Logging step status.
- Collecting diagnostic metadata.
- Cleaning temporary files **within step scope**, never deleting unauthorized resources.
- Sending controlled notifications without exposing secrets.

`BITBUCKET_EXIT_CODE` is populated inside `after-script` with the exit status of `script` (`0` for success, nonzero for failure).

### 12.2. Side-Effect-Free Error Inspection Example

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Validate and report
        script:
          - test -f README.md
        after-script:
          - echo "Script exit code: $BITBUCKET_EXIT_CODE"
          - |
            if [ "$BITBUCKET_EXIT_CODE" -ne 0 ]; then
              echo "Required file check failed; review this step's log"
            else
              echo "Required file check passed"
            fi
~~~

When `test` fails, `after-script` still prints the message. **Yet the step remains Failed.** Never assume a clean `after-script` run "fixes" a red step.

If a command inside `after-script` fails, subsequent `after-script` commands stop; an `after-script` failure **does not alter the step's reported status** per Atlassian. Never place mandatory checks solely inside `after-script` expecting them to block merges.

## 13. `final`: End-of-Pipeline Step

### 13.1. Differs from `after-script` in Scope

- `after-script` runs at the end of **a single step**.
- `final` is **a dedicated step at the end of a pipeline** for cleanup, log collection, analytics, or notifications—even if earlier steps failed, were skipped, or paused per product rules.

Example:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Validate repository
        script:
          - test -s README.md

    - final:
        name: Final sandbox summary
        script:
          - echo "Pipeline reached final reporting step"
~~~

Characteristics:

1. At most **one `final` step**, placed at the **very end** of the pipeline.
2. Must be preceded by **at least one normal step**.
3. Cannot be placed inside `stage` or `parallel`.
4. Cannot use `trigger: manual`, `deployment`, or `fail-fast` with `final`.
5. `final` supports selected options such as `image`, `runtime`, `caches`/`artifacts`, `condition`, and `on-fail` per official reference.
6. `final` may execute again on rerun/resume/redeploy, so keep side effects **idempotent**.

Use `final` for reporting and cleanup, never as a backdoor to deploy after a failed build. **Never attach production credentials to a `final` step** in order to "deploy even when tests fail."

### 13.2. Summary of the Three Post-Failure Mechanisms

| Mechanism | Scope | Can turn a critical failure into a green pipeline? |
| --- | --- | --- |
| `after-script` | End of one step, after script succeeds or fails | **No**; does not change step's reported status |
| `final` | Final step of a pipeline | **Not by default**; meant for cleanup/reporting |
| `on-fail: ignore` | Step/group failure strategy | **Yes, potentially**; overall run may pass despite ignored failure |

Thus `on-fail: ignore` affects overall outcome policy in a way `after-script` and `final` do not.

## 14. Real-World DevOps Scenarios

### 14.1. Monorepo with Payments and Orders

Repository layout:

~~~text
repo/
  services/orders/
  services/payments/
  docs/
  bitbucket-pipelines.yml
~~~

Requirements:

- Orders changed → run Orders tests.
- Payments changed → run Payments tests.
- Docs-only change → skip both service test suites if policy permits.
- PR touching multiple services → run all affected suites.
- Never produce a "false green" run when a required test was skipped due to non-PR last-commit evaluation.

**Recommended design:** configure `changesets.includePaths` on each step and run full checks in `pull-requests` per PR policy. Reviewers must inspect **Skipped** statuses before merging; merge checks should require the necessary builds on the latest commit.

### 14.2. On-Demand Deep Security Scan

The team has an expensive deep dependency scan unnecessary on every push.

Use a **`custom` pipeline** triggered intentionally by a user with Write access, or `trigger: manual` after normal CI steps. Never use `on-fail: ignore` to hide security scan failures if passing is required before release. When mandatory, enforce status in branch/PR policies per plan capabilities.

### 14.3. Staging Deploy Requiring Human Confirmation

Desired flow:

~~~text
Automated build/tests
  ↓
Reviewer verifies PR / merge policy
  ↓
Manual stage for staging
  ↓
Deployment check / smoke test
~~~

`trigger: manual` inserts a pause, **yet does not replace** deployment environment permissions, OIDC/secret scoping, branch restrictions, or change approvals. Never grant unreviewed PR code access to production via a manual button.

### 14.4. Intermittent Registry Errors

If `npm ci` or image pulls suffer transient network errors, consider `on-fail: retry` with a small retry cap plus logging and repeat-failure alerts. Never retry indefinitely. If the same error persists, investigate the registry, DNS, proxy, runner, or lockfile rather than raising `maxRetryCount`.

### 14.5. Advisory Lint While Tests Must Pass

A team is migrating formatting standards. Short-term plan:

- Advisory lint can use `on-fail: ignore` **if policy allows**.
- Mandatory unit, integration, and security tests keep `fail`.
- Reviewers explicitly note **lint still Failed** even when overall pipeline reports Successful.
- Set a deadline to remove `ignore` once the codebase is cleaned up.

Leaving `ignore` enabled long-term on mandatory checks erodes trust in CI signals.

## 15. Lab A — Conditional Steps Based on File Changes

### 15.1. Preparation

Sandbox repository containing committed `README.md`, `services/orders/order.txt`, and `docs/overview.md`. Ensure Pipelines is enabled, no deployment jobs exist, and you have Write permission.

### 15.2. Sample YAML

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Always check README
        script:
          - test -s README.md

    - step:
        name: Orders path test
        condition:
          changesets:
            includePaths:
              - "services/orders/**"
        script:
          - echo "Orders-specific check ran"
          - test -f services/orders/order.txt
~~~

### 15.3. Scenario

1. On the sandbox branch, commit a change to **only `docs/overview.md`**.
2. Push and open the run in **Pipelines**.
3. Verify `Always check README` is Successful and `Orders path test` is **Skipped**.
4. Commit a change to `services/orders/order.txt` in a second commit.
5. Push, open the new run, and verify **Orders path test runs**.
6. Record the **commit hash, changed files, and step statuses** for both runs.

| Commit | Change | Always check | Orders path test |
| --- | --- | --- | --- |
| A | `docs/overview.md` | Successful | Skipped |
| B | `services/orders/order.txt` | Successful | Successful if file exists |

**Key lesson:** Commit A's pipeline reports Successful even though the Orders test never ran. Commit B provides the actual test evidence for `includePaths`.

### 15.4. PR Extension

If permitted in the sandbox workspace:

1. Open a PR containing both commits A and B.
2. Add a `pull-requests` pipeline with the same Orders condition on the test branch.
3. Observe how PR `changesets` inspects all PR commits rather than only the last commit like non-PR pipelines.
4. Never alter branch protections on real repositories.

## 16. Lab B — Manual Steps and Custom Pipelines

### 16.1. Safe YAML

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Automatic base check
        script:
          - test -s README.md

    - step:
        name: Manual QA acknowledgment
        trigger: manual
        script:
          - echo "Manual step executed in sandbox"

  custom:
    inspect-sandbox:
      - step:
          name: Standalone on-demand check
          script:
            - test -s README.md
            - echo "Custom pipeline completed"
~~~

### 16.2. Steps

1. Commit the YAML to the sandbox branch and push.
2. Observe the automatic step running while the manual step waits.
3. Confirm the manual step does not auto-execute.
4. With a Write account, open the run → select the manual step → click Run.
5. Check logs to confirm `Manual step executed in sandbox` printed.
6. Open **Pipelines → Run pipeline**, choose the branch and **inspect-sandbox**, and run it.
7. Compare: `custom` creates a **new run**, whereas a manual step resumes an **existing run**.
8. To test failure blocking on another sandbox run, make the base check fail and confirm you cannot skip past the failure to trigger the manual step.

**Never test on production:** A Run button may trigger a live deploy. Always verify step name, YAML, and environment before clicking.

## 17. Lab C — `fail`, `retry`, `ignore`, and `after-script`

This exercise uses **standalone YAML snippets**; test one configuration at a time on your sandbox branch. Do not mix casually with manual deployments, parallel `fail-fast`, or real secrets.

### 17.1. `fail`: Errors Must Show Red

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Required file check
        script:
          - test -f FILE_NOT_PRESENT.md
~~~

Expected: step Failed and pipeline Failed. Record the `test` command log.

### 17.2. `retry`: Persistent Errors Do Not Self-Heal

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Retry demonstration
        on-fail:
          strategy: retry
          maxRetryCount: 2
        script:
          - test -f FILE_NOT_PRESENT.md
~~~

Expected: step retries up to the limit; because the file stays missing, it still ends Failed. Observe attempt counts and build-minute usage.

**Lesson:** Retry helps with transient/idempotent errors, not deterministic failures.

### 17.3. `ignore`: Overall Run May Turn Green Despite Failed Step

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Advisory check
        on-fail:
          strategy: ignore
        script:
          - exit 1

    - step:
        name: Required check
        script:
          - test -s README.md
~~~

Expected: Advisory check Failed; Required check proceeds and succeeds; overall run may report Successful. Note the distinction between step status and overall pipeline status.

### 17.4. `after-script`: Reports Exit Code Without Altering Result

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Failure report practice
        script:
          - test -f FILE_NOT_PRESENT.md
        after-script:
          - echo "Observed exit code = $BITBUCKET_EXIT_CODE"
~~~

Expected: step remains Failed; the exit code line prints after `script`. Never put `exit 0` in `after-script` expecting it to erase the `script` failure.

### 17.5. Outcome Comparison Table

| Configuration | Did step fail? | Do later steps run? | Overall status |
| --- | --- | --- | --- |
| Default / `fail` | Yes | Normal flow stops | Failed |
| `retry: 2`, deterministic error | Yes, after retries | Stops if retries fail | Failed |
| `ignore` | Yes, marked Failed | Yes | Can be Successful if rest passes |
| `after-script` | Yes | Unchanged normal flow | Still Failed |

**Restore the YAML** after the lab, push a clean commit, and confirm the pipeline behaves normally before opening a PR.

## 18. Troubleshooting Common Issues

| Symptom | Common cause | How to investigate |
| --- | --- | --- |
| No pipeline run created | Trigger mismatch, Pipelines disabled, YAML on wrong revision | Inspect `pipelines` selectors, branch, and root file |
| Step Skipped when expected to run | Wrong `includePaths`/`excludePaths` or only last commit evaluated | Check diff, PR vs. branch context, globs, and slashes |
| Step Failed instead of Skipped | Unevaluable `state` expression or script failed | Check logs/diagnostics and variable existence |
| `condition.state` cannot read secured variable | Secured/vault variables unsupported in conditions | Switch to a non-sensitive control flag |
| Manual step has no Run button | Placed first, prior step Failed, or missing Write access | Check pipeline structure and repository permissions |
| Manual step fails after long wait | Upstream artifact expired or run no longer valid | Check 14-day retention and run context |
| Custom pipeline doesn't run on push | Intended behavior for `custom` | Use Run pipeline, schedules, or explicit `triggers` rules |
| Lint step Failed yet overall green | `on-fail: ignore` configured | Inspect step details and check policy allowing ignore |
| Retries repeat without fixing error | Deterministic error or missing dependency/file | Stop retrying and fix source/config |
| Overall pipeline Failed yet `after-script` ran | `after-script` never overrides `script` status | Check original script's exit code |
| `final` step ran after error | `final` is designed for cleanup/reporting | Do not treat a green `final` step as CI passing |
| Parallel step aborted because sibling failed | `fail-fast: true` | Inspect parallel group and failure strategy |
| YAML rejects `on-fail` on deployment | `on-fail` is forbidden on deployments | Remove `on-fail` and follow deployment policy |
| Duplicate pipelines run on one push | Both traditional selectors and `triggers` matched | Audit all triggers and deduplicate |
| PR merged despite critical check failing | Check ignored/skipped or merge checks unenforced | Inspect step details and merge checklist on latest commit |
| Build minutes spike unexpectedly | Overlapping triggers, high retries, or repeated manual runs | Audit run history and trim unnecessary triggers/retries |

### 18.1. Short Decision Tree

~~~text
Did the expected step run?
├── No
│   ├── No run at all? → check pipeline trigger.
│   ├── Run exists, step Skipped? → check changesets/state.
│   └── Run exists, step Paused? → check manual step, permissions, artifacts.
└── Yes
    ├── Successful → check remaining steps and latest PR commit.
    └── Failed
        ├── on-fail fail → pipeline stops by default.
        ├── on-fail retry → check retry attempts/limits.
        ├── on-fail ignore → step red, overall run may be green.
        └── after-script/final → inspect report; failure conclusion unchanged.
~~~

## 19. Security, Permissions, and Merge Checks

### 19.1. Do Not Let Execution Conditions Bypass Reviews

A pipeline may execute only part of the suite:

- `condition` can skip a step.
- `on-fail: ignore` can yield an overall Successful pipeline despite a Failed step.
- `[skip ci]` in commit messages can skip automatic triggers where supported.
- `custom` pipelines do not run unless explicitly triggered.
- `manual` steps may still be waiting unexecuted.

If a protected branch requires only "one successful build," that alone **does not guarantee** all security and quality checks ran. Design merge checks around mandatory statuses on the **latest commit**, combined with approvals, unresolved tasks, and merge permissions.

Bitbucket Cloud **Premium** supports enforcing merge checks; on other configurations, the UI may warn without blocking. Never assume a green or red pipeline automatically blocks or permits merging—verify actual repository settings and policies.

### 19.2. Role of the User Triggering Manual Steps

Users with **Write** permission can trigger manual steps per product rules. Yet Write **does not mean** authority to approve production deployments on the team's behalf. When moving from `echo` demos to live deployments, separate CI and CD privileges:

- Restrict edits to `bitbucket-pipelines.yml` and deployable branches.
- Enforce organizational deployment permissions and approvers.
- Scope secured variables to repo/workspace/deployment appropriately, never embedding tokens in YAML.
- Prefer short-lived credentials/OIDC where supported, restricting runner and network access.
- Verify idempotency before retrying, rerunning, or resuming deployments.

### 19.3. Never Leak Secrets via Conditions or Logs

- `condition.state` does not support secured/vault variables; use only non-sensitive flags.
- Never run `env`, `printenv`, or `set -x` in steps holding secrets.
- Never use `after-script` to dump the environment when a script fails.
- Log masking does not guarantee catching encoded or transformed secrets.
- Never place credentials in practice files, PR comments, pipeline artifacts, or webhook payloads.

## 20. Self-Check Questions

1. How do `pipelines.branches` and `step.condition` solve different problems?
2. When `includePaths` does not match, is the step Skipped or Failed?
3. If one commit modifies docs and an earlier commit modifies Orders, how can `changesets` differ between a branch pipeline and a PR pipeline?
4. Does `excludePaths` run when at least one change falls outside the patterns, or only when all changes fall outside?
5. Why shouldn't `condition.state` use a variable `API_TOKEN` marked Secured?
6. If a variable referenced in a condition is unset, is the outcome guaranteed to be Skipped?
7. Can a manual step be the first step of the `default` pipeline?
8. Who has permission to trigger manual steps in Bitbucket Cloud?
9. How does a `custom` pipeline differ from a manual step regarding when a run is created?
10. Why can't you skip past a middle manual step to run a later manual step?
11. Is `on-fail: fail` the default behavior?
12. Does `maxRetryCount: 3` mean three retries or three total runs?
13. Why can `on-fail: ignore` mislead reviewers about CI status?
14. Does `after-script` turn a Failed step into Successful?
15. How does `final` differ from `after-script` in scope and restrictions?
16. What is `fail-fast` used for in a `parallel` group?
17. Can retry/ignore and `fail-fast` be combined in the same parallel group?
18. Is a Skipped step proof that a security test passed?
19. Why does a manual gate not replace deployment permissions?
20. When a PR shows a green pipeline yet one step was ignored, what should you check before merging?

### Core Answer Hints

- **Q1:** Branch selectors decide which pipeline starts; conditions decide which steps execute inside the run.
- **Q2:** Skipped when the condition cleanly evaluates to false.
- **Q3:** PR pipelines inspect all related commits; non-PR pipelines typically inspect only the latest commit.
- **Q4:** Whenever at least one changed file falls outside the excluded patterns, the step runs.
- **Q7:** No; the first element must be automatic, or use a `custom` pipeline for an all-manual run.
- **Q8:** Repository members with Write permission.
- **Q12:** Up to three **retries after the initial attempt**, if failures persist.
- **Q13:** The step stays Failed while the overall pipeline status can appear Successful.
- **Q14:** No; `after-script` never overrides the script's outcome.
- **Q16:** Early termination of sibling steps when one parallel branch fails.
- **Q18:** No; Skipped means the check never executed.

## 21. Team Repository Adoption Checklist

- [ ] I understand pipeline triggers, step conditions, and failure strategies are three separate layers.
- [ ] I verified YAML sits at the repo root on the right branch/commit.
- [ ] I use globs with `includePaths`/`excludePaths` and understand PR vs. non-PR changeset rules.
- [ ] I never cite a Skipped step as proof tests passed.
- [ ] I use only non-sensitive variables in `condition.state`.
- [ ] I understand an unevaluable condition can fail a step.
- [ ] I do not place a manual step/stage first; I use `custom` for manual-only pipelines.
- [ ] I understand Write access requirements and the 14-day artifact retention limit for manual steps.
- [ ] I use `retry` only for safe/idempotent tasks with a small retry cap.
- [ ] I never apply `ignore` to mandatory security, quality, or release checks.
- [ ] I understand the distinct effects of `after-script`, `final`, and `on-fail`.
- [ ] I never mix `fail-fast` with `ignore`/`retry` inside a parallel group.
- [ ] I account for build minutes, overlapping triggers, and extra automated runs.
- [ ] I protect `bitbucket-pipelines.yml` changes with PRs and code reviews.
- [ ] I verify merge checks, latest commit, approvals, and tasks before merging.
- [ ] I never rely on a manual step as the sole production authorization mechanism.
- [ ] I tested fail/skip/manual/retry/ignore scenarios **in a sandbox** without impacting live systems.

## Official References

- [Atlassian Support — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `condition`, `trigger: manual`, `on-fail`, `after-script`, `final`, `fail-fast`, and constraints.
- [Atlassian Support — Dynamic step conditions](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-step-conditions/): variable expressions, changesets, evaluation timing, and Skipped/Failed behavior.
- [Atlassian Support — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/): grouping steps in stages, conditions, and manual stages.
- [Atlassian Support — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): `default`, `branches`, `pull-requests`, `tags`, `custom`, and expression `triggers`.
- [Atlassian Support — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): running custom pipelines, branch/commit triggers, and Write permissions.
- [Atlassian Support — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): full `bitbucket-pipelines.yml` reference.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): built-in variables, `BITBUCKET_EXIT_CODE`, scoped variables, and secured variables.
- [Atlassian Support — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): step/run statuses, logs, reruns, and diagnostics.
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): build/approval/task merge checks and enforcement.

> **Key takeaway:** **Execution conditions** skip unnecessary work; **manual steps and custom pipelines** insert deliberate checkpoints; **failure strategies** control whether errors halt, retry, or remain advisory. Sound design ensures mandatory checks actually run, prevents hiding failures on pull requests, and never substitutes technical flags for release authorization and approvals.
