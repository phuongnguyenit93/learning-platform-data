# Creating Manual or Scheduled Pipelines on Bitbucket Cloud

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the differences between **automatic pipelines on push/PR**, **manually run custom pipelines**, **manual steps**, and **scheduled pipelines**.
2. Declare pipelines in `bitbucket-pipelines.yml` at the repository root using `pipelines.custom`, `pipelines.branches`, `variables`, `step`, and `script`.
3. Trigger a pipeline via **Run pipeline** from the Pipelines, Branches, or Commits pages, identifying the right **branch, commit SHA, and pipeline name**.
4. Create schedules under **Pipelines → Schedules**, selecting branch/pipeline/frequency, and understanding how Bitbucket stores schedules in **UTC** and picks run times within a **time window** rather than guaranteeing exact-minute execution.
5. Use controlled input variables; distinguish custom pipeline runtime parameters from **secured repository/deployment variables**.
6. Monitor pipeline runs, logs, commits, tests, artifacts, and runner errors; diagnose "custom pipeline missing", "schedule did not run", and "ran on unexpected SHA".
7. Design manual/scheduled runs aligned with **pull requests, code reviews, merge checks, access permissions, webhooks, and security** in DevOps collaboration.

This lesson belongs to the **Pipelines Basics** chapter of the **COLLABORATION_BITBUCKET** module. Alongside workspaces, Git repositories, branches, pull requests, and code reviews, Bitbucket Pipelines automates testing/packaging/deployment right next to source code. Not every workflow should run on every commit: some tasks need a human to trigger them after reviewing results, or require periodic checks regardless of pushes. This lesson focuses on **creating and operating those two trigger styles**, not automatically deploying to production or bypassing merge checks.

> **Scope:** Bitbucket **Cloud** and `bitbucket-pipelines.yml`. Example repos, branches, scripts, and outputs are **hypothetical**, not executed pipelines. Button labels may vary by current UI, plan, and permissions. UI-created schedules support hours/frequencies per Atlassian docs; exact execution behavior and availability depend on service conditions. Never put real secrets or production tokens into examples.

## 1. When Do You Need Manual or Scheduled Pipelines?

### 1.1. Three Distinct DevOps Needs

| Need | Example | Appropriate Trigger Type |
| --- | --- | --- |
| Check on every code change | Unit tests when pushing to `main` | `pipelines.branches` or `default`. |
| Run tasks on demand | QA wants to re-run integration tests before a release | **Custom pipeline** and the **Run pipeline** button. |
| Run periodic jobs | Daily dependency scan; weekly sandbox API check | **Scheduled pipeline** from UI or authorized API. |

Additionally, an automatic pipeline can contain a **manual step** mid-flow—for example, running automated tests first and then requiring an operator to authorize staging deployment. That is a **pause/wait within an already-created run**, not a definition for a manual-only pipeline.

### 1.2. Trigger Flow Diagram

```mermaid
flowchart LR
    G["Push/PR or branch event"] --> A["Automatic pipeline<br/>default/branches/pull-requests"]
    U["User with Write access"] --> M["Run pipeline<br/>pick branch/commit"]
    T["Repository schedule<br/>hourly/daily/weekly"] --> S["Scheduled run<br/>HEAD of chosen branch"]
    M --> C["Matching pipeline config<br/>especially custom"]
    S --> C
    A --> L["Steps: build/test/scan"]
    C --> L
    L --> R{"Manual step<br/>downstream?"}
    R -- "Yes" --> P["Wait for authorized user<br/>to click Run on step"]
    R -- "No" --> E["Run outcome,<br/>logs and tests"]
    P --> E
```

The diagram shows **one pipeline can be started in multiple ways**, yet **automatic rules** and **manual steps** belong to different configuration layers.

### 1.3. Comparing Four Concepts

| Concept | Configuration | When Does It Run? | Notes |
| --- | --- | --- | --- |
| **Automatic pipeline** | `pipelines.default`, `branches`, `pull-requests`, `tags` | When an event matches conditions | Can still be triggered manually as supported by UI. |
| **Custom pipeline** | `pipelines.custom.<name>` | Only when invoked manually, scheduled, or via supported explicit triggers | **Does not run automatically on push** merely by existing in YAML. |
| **Manual step** | `trigger: manual` inside a `step`/`stage` | Reaches the step after prior steps succeed and waits for a user to continue | **Cannot be the first step** of a pipeline. |
| **Scheduled pipeline** | Schedule saved in repository via **Pipelines → Schedules** or API | On schedule, **can run even without new commits** | Can target a custom pipeline; runs on **selected branch HEAD**. |

**Two common misconceptions:** Adding `trigger: manual` to the first step will not create a manual-only pipeline. And adding `custom` to YAML **does not create a schedule automatically**; schedules are separate Bitbucket configurations.

## 2. Preparing Repository and Permissions Before Creating a Pipeline

### 2.1. Initial Prerequisites

Suppose the Checkout team uses a hypothetical repository `acme-lab/checkout-api` with branches `main` and `feature/PAY-142-validate-order`.

Before continuing, verify:

1. Logged into the right **workspace** and **repository** on Bitbucket Cloud.
2. Repository has **Bitbucket Pipelines enabled** per workspace permissions and plan.
3. `bitbucket-pipelines.yml` is at the **repository root**, named accurately, with valid YAML.
4. The file is committed/pushed to **the branch you will select when clicking Run or creating a Schedule**.
5. You know the target branch/commit; scripts in the pipeline **actually exist** and match the runtime.
6. The user has **Write permission** on the repository to trigger pipelines manually, per Atlassian documentation; creating/editing/deleting schedules may require additional appropriate permissions.
7. Sufficient **build minutes/quota** and compatible runners exist without violating workspace usage policies.
8. Environment variables, secrets, and deployment environments are properly scoped, never hardcoded in YAML.

For users with Read-only access, the practice lab can stop at **observing configurations and reading runs** (if permitted) without running jobs or altering schedules.

### 2.2. Checking Files with Git

```bash
git status -sb
git remote -v
git fetch origin
git branch -a
git ls-tree -r --name-only origin/main -- bitbucket-pipelines.yml
git log -1 --format="%H %s" origin/main
```

`git ls-tree` checks whether the file exists in the **remote main snapshot** at fetch time. If choosing another branch when running, verify **the file on that branch** rather than assuming `main`'s YAML applies everywhere.

### 2.3. YAML Change Lifecycle

1. Developer proposes `bitbucket-pipelines.yml` via branch/PR.
2. Reviewers inspect executed commands, permissions, runners, secrets, and deployment risks.
3. CI/merge checks execute per policy.
4. Merge or update into the authorized branch.
5. Test **a custom pipeline with no dangerous side effects**.
6. Only after verification, create schedules or expand to resource-intensive jobs.

Because Pipelines YAML is **code capable of executing shell commands**, every edit must be reviewed like code—even more strictly if the job holds secrets or production environment permissions.

## 3. Basic `bitbucket-pipelines.yml` Structure

### 3.1. Key Keywords

| Keyword | Purpose |
| --- | --- |
| `image` | Default Docker image for steps running on supported Docker runtimes. |
| `pipelines` | Groups pipeline definitions by trigger. |
| `default` | Default automatic pipeline definition when no branch-specific rule matches. |
| `branches` | Selects config by pushed branch name. |
| `pull-requests` | Pipeline when matching PRs/events trigger. |
| `tags` | Pipeline by Git tag. |
| `custom` | Pipeline invoked manually, on schedule, or via explicit trigger. |
| `step` | Execution unit with name, environment, script, caches, artifacts, etc. |
| `script` | List of commands executed inside the step. |
| `variables` | Declares parameters users can choose for a custom pipeline. |
| `trigger: manual` | Step or stage waiting for user continuation, not a pipeline-wide trigger. |
| `runs-on` | Selects runner type/labels when using supported self-hosted runners. |

Different configuration blocks can coexist in the same file. **However**, you must understand which triggers cause jobs to run automatically so ordinary pushes do not inadvertently gain release privileges.

### 3.2. Smallest Example: Pipeline Running Only When Called

```yaml
image: alpine:3.20

pipelines:
  custom:
    say-hello-on-demand:
      - step:
          name: Hello from manual pipeline
          script:
            - echo "Running a custom pipeline"
            - echo "Commit is $BITBUCKET_COMMIT"
```

Explanation:

- `custom` declares a pipeline named `say-hello-on-demand`.
- Contains **one step** running in an Alpine image.
- `BITBUCKET_COMMIT` is a Pipelines default variable indicating the run's commit.
- Declaring this config alone **does not create a schedule and does not run automatically on push**.
- The example only runs `echo`; it does not upload, delete, modify data, or deploy.

Image names/versions are illustrative. In real practice, choose team-tested images and track security updates.

### 3.3. Configuring Both Automatic and Custom Together

```yaml
image: node:22

pipelines:
  branches:
    main:
      - step:
          name: Test after push to main
          script:
            - npm ci
            - npm test

  custom:
    qa-on-demand:
      - step:
          name: QA run when requested
          script:
            - npm ci
            - npm test
```

With this configuration:

- Pushing code to `main` automatically runs `Test after push to main`.
- `qa-on-demand` **does not run on push**, only when explicitly invoked.
- Both can share the same test commands yet are **triggered independently**, generating separate runs and build numbers.
- Requires a Node.js repository with `package.json` and a working `test` script; otherwise pipelines fail despite valid YAML syntax.

### 3.4. Configuration Is Not Execution Evidence

A successfully committed YAML file only proves **a pipeline definition exists in Git**. To conclude a pipeline ran well, inspect **Pipelines run ID, SHA, status, logs, tests, and artifacts**; never assume tests passed simply because YAML contains `npm test`.

## 4. Creating and Manually Triggering a Custom Pipeline

### 4.1. Preparing the Custom Definition

Suppose QA wants to actively re-run basic checks before a demo:

```yaml
image: node:22

pipelines:
  custom:
    qa-smoke:
      - step:
          name: Run QA smoke tests
          script:
            - npm ci
            - npm run test:smoke
```

Conditions for this example to succeed: the repository must have `package.json`, a compatible lockfile, and a `test:smoke` script; the build image must be able to access approved dependencies. If `test:smoke` does not exist, substitute an existing `npm test` before committing YAML.

After review, committing, and pushing `bitbucket-pipelines.yml` to the permitted target branch, **`qa-smoke`** will appear when users pick the branch holding that configuration.

### 4.2. Running from the Pipelines Page

On Bitbucket Cloud:

1. Open the right **workspace/repository**.
2. Go to **Pipelines**.
3. Select **Run pipeline**.
4. In the dialog, select the **branch** to run, such as `main` or an assigned sandbox branch.
5. Select `qa-smoke` under **Custom** (presentation varies by UI).
6. If YAML defines runtime variables, enter allowed **non-sensitive** values.
7. Double-check branch, pipeline, and scope; click **Run**.
8. Open the newly created run, recording **build number/run ID, commit SHA, status, and logs**.

**Important:** The same name `qa-smoke` can exist in two branches' YAML files with different command contents. The selected branch determines which revision and configuration file are used; do not assume every run uses the latest YAML on `main`.

### 4.3. Running from the Branches Page

Atlassian documents the flow:

1. Go to repository → **Branches**.
2. Locate the branch you want to run.
3. Open menu `…` → **Run pipeline for a branch**.
4. Choose the appropriate pipeline (e.g., **Custom → qa-smoke**) and inputs if any.
5. Click **Run**, then monitor in Pipelines.

The advantage is clearly seeing the branch from the start. However, branch HEAD may shift right before clicking Run if multiple developers push continuously. **Always verify the commit SHA on the actual run.**

### 4.4. Running from the Commits Page

When needing to check **a fixed revision**, such as reproducing a test on commit `a13f4c9`:

1. Go to repository **Commits**.
2. Select the commit with the desired SHA.
3. Select **Run pipeline**.
4. Choose an available pipeline for that revision and confirm.
5. When the run starts, cross-check the **displayed commit SHA** against the selected SHA.

Custom pipeline availability must align with the configuration present on the chosen revision/branch. Never claim "commit A was run" merely because you viewed commit A in the UI; take facts from **run details**.

### 4.5. Comparing Branch-Based vs. Commit-Based Runs

| Selection Method | Strength | Note |
| --- | --- | --- |
| **Run from Pipelines/Branches** | Easy to pick current branch for quick checks | HEAD can shift between runs. |
| **Run from Commits** | Targets an exact revision to reproduce bugs | Must confirm pipeline config exists on that revision. |
| **Scheduled run** | No manual click needed, repeats periodically | **Uses branch HEAD at schedule execution time**, not frozen at schedule creation. |

In test reports, record **branch + commit SHA + build number**, rather than just "ran QA pipeline".

## 5. Adding Parameters to a Custom Pipeline

### 5.1. When Are Runtime Variables Needed?

A custom pipeline might run two different suites, such as `smoke` and `regression`. Instead of maintaining two near-identical pipelines, use **input variables** declared under `variables` in the custom pipeline.

```yaml
image: node:22

pipelines:
  custom:
    qa-on-demand:
      - variables:
          - name: TEST_SUITE
            default: smoke
            allowed-values:
              - smoke
              - regression
            description: Choose the approved test suite
      - step:
          name: Execute selected test suite
          script:
            - npm ci
            - |
              if [ "$TEST_SUITE" = "regression" ]; then
                npm run test:regression
              else
                npm run test:smoke
              fi
```

Explanation:

- `variables` sits **before the steps** inside a custom pipeline.
- `name` is the variable read by scripts via `$TEST_SUITE`.
- `default` is the value used when no other option is chosen.
- `allowed-values` restricts displayed/declared choices for the input.
- `description` helps users understand the parameter.
- Shell commands use **value comparison** to select specific scripts rather than passing raw input to `eval`.

The template assumes `package.json` contains both `test:smoke` and `test:regression`. Adapt to your real repo; if either script is missing, YAML parses cleanly yet the step fails at runtime.

### 5.2. Never Use Regular Parameters to Store Secrets

Never enter tokens, passwords, or private keys into the variable prompt during **Run pipeline** as though it were a secret store. Runtime variables belong to pipeline run context and are not a secret storage mechanism; values may leak via UI, command lines/logs, or run viewing permissions depending on flow.

For secrets:

- Use **Repository settings → Pipelines → Repository variables**, marking variables **Secured** when appropriate.
- Use **Workspace variables** for shared values only when permissions/scope are safe.
- Use **Deployment variables** to isolate environments, such as staging vs. production tokens.
- Restrict who can **modify pipeline YAML and run code** capable of reading secrets.
- Avoid `echo "$TOKEN"`, `set -x`, and uploading logs containing auth details.

Per Atlassian documentation, precedence among identically named variables can follow **Pipeline > Deployment > Repository > Workspace**. Therefore, be cautious if a runtime variable deliberately collides with a configured secret's name; never let user input silently override critical variables uncontrolled.

### 5.3. Schedules and Custom Variables

A schedule **has no interactive user present at job start time** to enter input values. Thus, if a custom pipeline will be scheduled, you should:

1. Provide `default` values for necessary variables where conditions permit.
2. Not depend on interactive prompts from a person at schedule time.
3. Prefer a dedicated custom pipeline for scheduled jobs if fixed behavior is required.
4. For higher-risk checks, document which variables are supported and which must come from secured variables.

The `qa-on-demand` example defaults `TEST_SUITE` to `smoke`; this defines behavior when no input is entered. However, **do not assume a schedule will remember an arbitrary value a user typed during a previous manual run**.

## 6. Distinguishing Manual Pipelines from Manual Steps

### 6.1. Why Not Put `trigger: manual` on the First Step?

Atlassian rules specify **a manual step or stage cannot be the first element** of a pipeline. Reason: a pipeline must be created and started before a step can pause waiting for user continuation. To keep an entire pipeline from **running automatically**, define it under `pipelines.custom`.

### 6.2. Example Automatic Pipeline with a Downstream Manual Step

```yaml
image: node:22

pipelines:
  branches:
    main:
      - step:
          name: Build and test
          script:
            - npm ci
            - npm test
            - npm run build
          artifacts:
            - dist/**
      - step:
          name: Manually approve sandbox publish
          trigger: manual
          script:
            - echo "This is a sandbox placeholder, not a deployment"
            - ls -la dist
```

Meaning:

1. Pushing to `main` automatically starts the pipeline.
2. `Build and test` runs first; if it fails, the next step is not ready to run as a shortcut.
3. Once prior steps pass, the pipeline **pauses** at `Manually approve sandbox publish`.
4. Authorized users can click to run this step from the Pipelines UI.
5. The illustrative step only prints a message and lists files in `dist`; **it does not actually deploy**.

**Do not call this a "manual-only pipeline"**: the pipeline was created automatically on push, and only the final step waits for a user.

### 6.3. Manual Step Limits to Remember

Per Atlassian documentation:

- Cannot be the **first step/stage**.
- Executes in **declared order**, without skipping earlier manual steps.
- Can only proceed after the preceding step/stage succeeds.
- The user continuing it needs **Write access** to the repository.
- Pipeline artifacts have retention limits: Step options docs note artifacts from earlier steps are retained for only **14 days**, after which manual steps depending on those artifacts can no longer run as intended.

This last point matters for "test today, deploy weeks later" workflows: if long-lived stable artifacts are required, use an artifact registry or release store per policy; **do not expect temporary pipeline artifacts to remain available indefinitely**.

### 6.4. Which Mechanism to Choose?

| Requirement | Right Mechanism |
| --- | --- |
| QA wants to run tests on demand at any time | **Custom pipeline**. |
| Team wants weekly dependency scanning | **Custom pipeline + Schedule**. |
| Builds always run on push, but a later step needs approval | **Automatic pipeline + manual step**. |
| Want to replay a pipeline on an old commit | **Run pipeline from Commits**, verifying revision/config. |
| Want to separate auth and production deploy controls | Manual step + deployment permissions + release policy, not `trigger: manual` alone. |

## 7. Creating a Scheduled Pipeline on Bitbucket Cloud

### 7.1. What Problem Do Schedules Solve?

Suppose Checkout wants to test sandbox API paths every morning, even if no new commit landed the day before. Instead of someone remembering to click Run, they create a schedule for custom pipeline `daily-sandbox-check` on branch `main`.

Suitable tasks:

- Periodic dependency checks in permitted environments.
- Running long regression suites during off-peak developer hours.
- Verifying build reproducibility or images/toolchains.
- Generating quality reports, test pass rates, or non-sensitive artifacts.
- Controlled integration checks against sandbox/test environments.

Avoid using ungated schedules to **deploy to production, delete data, rotate secrets, alter IAM, or purge sensitive resources**, unless covered by dedicated permission design, approvals, and runbooks.

### 7.2. Custom Pipelines Can Be Scheduled

A simple example for a Node.js repository:

```yaml
image: node:22

pipelines:
  custom:
    daily-sandbox-check:
      - step:
          name: Run daily test suite
          script:
            - npm ci
            - npm test
            - echo "Daily tests executed for commit $BITBUCKET_COMMIT"
```

After committing this config to `main`, `daily-sandbox-check` becomes selectable in **New schedule**. This YAML itself **contains no schedule times**. Schedules are resources stored/configured separately in Bitbucket.

### 7.3. Steps to Create a Schedule in the UI

Per Atlassian's **Scheduled and manually triggered pipelines** documentation:

1. Open the right repository on Bitbucket Cloud.
2. Go to **Pipelines** and locate **Schedules** in the top right or corresponding UI section.
3. Select **New schedule**.
4. Select the **Branch** to run, e.g., `main`.
5. Select the matching **Pipeline**, e.g., `daily-sandbox-check`.
6. Select **Schedule**: one of the UI-supported intervals such as **hourly, daily, or weekly**.
7. Choose the time/window in the UI; note how it displays in **local time**.
8. Save the schedule if authorized and approved.
9. Return to the schedules list to verify branch, pipeline, frequency, and status.
10. When the schedule creates an actual run, open **Pipelines history** to verify **trigger, commit SHA, steps, and result**.

**Adding `schedule: "09:00"` to YAML does not magically create a schedule** under this mechanism. To change schedules, manage them in the UI or via REST API if permitted by the organization.

### 7.4. Which Commit Does a Schedule Use?

Atlassian documentation explicitly states **schedules run on the HEAD commit of the chosen branch**.

Suppose:

```text
Monday:    main -> commit A
Tuesday:   main -> commit B
Wednesday: main -> commit C
Schedule:  daily-sandbox-check on main, running daily
```

Expected runs:

- Monday's run uses **HEAD A**, if that is HEAD when the run starts.
- Tuesday uses **HEAD B**.
- Wednesday uses **HEAD C**.

No new pushes? The schedule still creates a new run **on the same SHA** because it is time-based testing, not commit-triggered.

**Do not assume "the schedule was created when `main` was at A" means every run uses A.** To reproduce a specific release build, operators must check the actual SHA or trigger a manual run for that specific commit.

### 7.5. YAML Must Exist on the Branch Selected by the Schedule

A common mistake: a developer adds `daily-sandbox-check` on `feature/pipeline-tuning`, yet creates a schedule targeting `main` which lacks that definition. Bitbucket cannot select/run that pipeline on `main`.

Solution:

1. Inspect `bitbucket-pipelines.yml` on the **selected branch**.
2. Confirm the custom pipeline config has been merged/pushed to that branch.
3. Verify exact casing of the pipeline name.
4. Check repository permissions, Pipelines enabled, and YAML validation.
5. Save the schedule only after choosing the right branch/pipeline.

### 7.6. Schedules Run in Addition to Other Triggers

Atlassian notes **scheduled pipelines run in addition to** commit-triggered or manual builds. If the same automated checks are also scheduled, a single day might show:

```text
08:15  Developer pushes main -> auto build
09:00  Schedule window -> scheduled build (main HEAD)
09:30  QA clicks Run pipeline -> manual build
```

These are **three independent runs**; they may test the same SHA or different SHAs depending on timing. Teams must budget for **build minutes and runner capacity**, and prevent side effects when two runs overlap.

### 7.7. Local Time, UTC, and Non-Exact Minute Execution

The easiest point of confusion is **schedule semantics in the UI**:

- Users pick **local time** in the UI.
- Bitbucket stores schedules in **UTC**, which per documentation **does not automatically adjust for daylight saving time (DST)**.
- A schedule may trigger **any time within the chosen hour/window** to distribute system load.
- Therefore, **never promise execution at exactly 09:00:00** when selecting the 09:00 window.

Example for a team in **Vietnam UTC+07:00**:

| User Selection in UI | Equivalent UTC | Things to Note |
| --- | --- | --- |
| Daily at **09:00 Vietnam time** window | Starting around **02:00 UTC** | Bitbucket may start at any moment within the chosen window. |
| Mondays, **08:00 Vietnam time** window | Around **01:00 UTC Monday** | Verify day alignment across timezones. |
| Hourly | Not pinned to a fixed minute from UI | Monitor actual runs and total runner load. |

Vietnam has no DST; if team members operate in DST timezones or the schedule was created from another timezone, verify how the UI converts times against current UTC. For strict **minute-level SLA timing**, do not rely on UI schedules as exact timers; use proper orchestration and monitoring.

### 7.8. Deleting or Modifying Schedules

Under **Pipelines → Schedules**, the list shows repository schedules. Per Atlassian instructions, authorized users can delete a schedule using the **trash icon**. The REST API supports reading, creating, updating, and deleting schedules by UUID.

Before deleting:

- Verify the exact **repo, branch, pipeline, frequency, and owner**.
- Check whether any QA/DevOps team depends on periodic reports.
- Check running builds: **deleting a schedule does not necessarily stop an already-started run**.
- Keep an audit record and notify affected stakeholders.
- If pausing temporarily, prefer platform/policy-supported **disable** controls instead of destroying and recreating without records.

**Never delete production schedules** solely for a lab exercise.

## 8. Comparison Table of Trigger Scenarios

| Scenario | Auto-Run on Push? | Human Click at Run Time? | Revision Used | Risks to Consider |
| --- | --- | --- | --- | --- |
| `branches.main` | Yes, on matching push | No | Commit of push event | Can run constantly during frequent pushes. |
| `custom.qa-on-demand` | No | **Yes**, via UI run | Selected branch/commit | Wrong branch selected, invalid variable input. |
| `custom.daily-sandbox-check` + schedule | Not on push; yes on schedule | No per run | **Branch HEAD at schedule run time** | Moving SHA; runs periodically even with zero pushes. |
| `branches.main` + `trigger: manual` on step 2 | Pipeline yes; step 2 waits | **Yes**, at step 2 | Initial run revision | Artifacts/approvals may expire during long waits. |
| `branches.main` both pushed and scheduled | Yes and scheduled | No for automated runs | Potentially different SHAs | Duplicate runs, higher cost, overlap. |

### 8.1. When Exactly-Once Semantics Per Change Are Needed

You cannot rely solely on pipeline names for **exactly once**. If a pipeline has side effects like sending reports, creating issues, or calling external APIs, pick a business idempotency key:

```text
repository UUID + pipeline name + commit SHA + target + execution period
```

For scheduled tasks, **the same SHA on two different days may represent two legitimate runs**. Thus the key may need to include the **date/check period**. For release tasks, keys should include **artifact digest/version and environment**, avoiding deploying the same artifact twice from overlapping manual and scheduled runs.

### 8.2. Avoiding Overlap and Resource Contention

If a schedule runs hourly yet takes 90 minutes, multiple runs may contend over the sandbox database, runners, or quotas. Teams should:

- Measure average and P95 job duration.
- Lower frequency or split workloads when needed.
- Design tasks to be safe when re-run (idempotent).
- Implement application locks/job queues if resources forbid concurrent runs.
- Enforce timeouts, retries, and cleanup inside jobs.
- Monitor pending/stuck runs caused by missing runners.

## 9. Observing Pipeline Runs and Verifying Results

### 9.1. Reading Pipelines History

After clicking Run or when a schedule window fires:

1. Open the right repository → **Pipelines**.
2. In **Pipelines history**, filter by branch, status, pipeline type, or trigger type if supported by UI.
3. Select the run under inspection; inspect **build number**, commit SHA, pipeline name, and trigger type.
4. Open each **step** to read logs and duration.
5. Check test reports/artifacts if configured and displayed by the product.
6. Record run timestamp, outcome, and responsible person/team.
7. If rerunning, clarify whether you are rerunning on the **old commit** or running a new pipeline on an updated branch HEAD.

**Do not conflate runs** merely because they share a pipeline name. Build `#210` run manually on SHA A and build `#211` triggered by a schedule on SHA B are two distinct pieces of evidence.

### 9.2. Statuses to Distinguish

| UI Status (Display May Vary) | Meaning | Appropriate Action |
| --- | --- | --- |
| **Pending** | Waiting on environment/resources or not yet started | Check runners/quotas, timing, and execution conditions. |
| **In progress** | Pipeline or step is running | Monitor progress; do not mark PASS prematurely. |
| **Successful** | Executed steps reported success | Verify **run SHA**, steps, and test scope before using as a merge gate. |
| **Failed** | A step or operation failed | Open logs, locate failing command, fix root cause. |
| **Stopped** | Run halted by user or system event | Do not treat as passed; investigate cause. |
| **Paused / waiting at manual step** | Waiting for action by an authorized user | Verify prior steps, permissions, and artifact status. |

**Green results apply only to commands that actually ran.** If YAML only runs `echo "ok"`, "Successful" does not prove application tests passed. Evidence requires valid test commands, outputs, and commit/revision linkage.

### 9.3. Fields to Record in Reports

```text
Repository: acme-lab/checkout-api
Branch:     main
Commit:     <FULL_SHA>
Pipeline:   daily-sandbox-check
Trigger:    SCHEDULED / MANUAL (per actual run)
Run:        <BUILD_NUMBER_AND_LINK>
Started:    <TIMESTAMP_UTC>
Status:     <ACTUAL_STATE>
Steps:      <ACTUAL_LIST>
Runner:     <HOSTED_OR_SELF_HOSTED_IF_KNOWN>
Tests:      <RESULTS_OR_NOT_CONFIGURED>
Artifacts:  <LINK_OR_NONE>
Owner:      <RESPONSIBLE_TEAM>
```

This is a **reporting template**, not real run data. When fields are missing, record **UNKNOWN/unverified**—never fabricate SUCCESSFUL.

### 9.4. Comparing Scheduled Runs

A daily schedule might show:

| Illustrative Day | `main` Commit at Run | Illustrative Result | Observation |
| --- | --- | --- | --- |
| Day A | `a111...` | Successful | Test suite stable at revision A. |
| Day B | `a111...` | Failed | No new code, yet dependencies/network/time-sensitive tests changed. |
| Day C | `b222...` | Successful | Distinguish test fixes from code fixes. |

The contrast between Day A and Day B demonstrates **periodic testing has value even when SHA is unchanged**. It also reminds teams that environments, dependencies, data, and external services drift; build reproducibility requires controlling those factors.

### 9.5. Artifacts and Caches

- **Caches** speed up dependency installation, not serve as trusted releases or sole test data sources.
- **Pipelines artifacts** pass/store outputs within pipeline retention limits; they are not automatically saved in Git or Downloads.
- On long-waiting manual steps, artifacts may expire before continuation.
- Never place tokens, PII, private keys, or customer data into artifacts/logs.
- For long-term deployment input artifacts, use an appropriate registry/store recording **digest + commit SHA + build run**.

## 10. REST API for Automated Schedule and Run Management

Beginners should start in the **Bitbucket Cloud UI**. For larger systems, Bitbucket REST API 2.0 provides endpoints to read schedules and runs, or create/update schedules when authorized. The API is not required for the basic lab.

### 10.1. Relevant Endpoints

| Purpose | Method | Path Relative to `/2.0` |
| --- | --- | --- |
| List pipeline runs | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines` |
| Run a pipeline | `POST` | `/repositories/{workspace}/{repo_slug}/pipelines` |
| Get run by UUID | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}` |
| List schedules | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines_config/schedules` |
| Create schedule | `POST` | `/repositories/{workspace}/{repo_slug}/pipelines_config/schedules` |
| Get/update/delete schedule | `GET/PUT/DELETE` | `/repositories/{workspace}/{repo_slug}/pipelines_config/schedules/{schedule_uuid}` |
| List executions of a schedule | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines_config/schedules/{schedule_uuid}/executions` |

The REST API uses **`pipelines`** for runs, whereas the schedules path is **`pipelines_config/schedules`** (with an underscore), not `pipelines/schedules`. That is a very common URL mistake.

### 10.2. API Permissions

Per Pipelines REST API documentation:

- Reading runs/schedules: OAuth `pipeline` or API token scope `read:pipeline:bitbucket` depending on auth method.
- Running pipelines/creating/updating schedules: OAuth `pipeline:write` and required read/write scopes per token type/endpoint; write API tokens use `write:pipeline:bitbucket`, and some schedule-creation endpoints require both read + write.
- Tokens must still belong to an identity authorized for the repository; scopes do not automatically grant access across all repositories.
- **Never store tokens in YAML, request URLs, or logs.**

### 10.3. Read-Only API Example Listing Schedules

The Bash example below assumes `BB_ACCESS_TOKEN` is an **appropriate Bearer access token**; Atlassian scoped API tokens may use different auth mechanisms—follow that token type's documentation:

```bash
export BB_WORKSPACE="acme-lab"
export BB_REPO="checkout-api"
export BB_API="https://api.bitbucket.org/2.0"

curl --fail --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_API}/repositories/${BB_WORKSPACE}/${BB_REPO}/pipelines_config/schedules"
```

Responses may include `values[]`, `next`, and fields like `uuid`, `enabled`, `target`, `cron_pattern`. **Follow all pagination** when auditing all schedules in a repo.

### 10.4. Cron Patterns for API-Created Schedules

Atlassian documentation notes API-created schedules may appear as a **Cron expression** in the UI, e.g., `0 10 15 * *`. REST API schedules contain `cron_pattern` along with `target` and `enabled`.

Illustrative **example of reading five-field cron**, not a tested schedule-creation request:

```text
0 2 * * *        # Minute 0, hour 02:00 UTC, daily
0 1 * * 1        # Minute 0, hour 01:00 UTC, Monday
```

**Do not assume UI-created schedules guarantee execution at minute 0**, nor blindly copy cron strings from external systems without checking Bitbucket's rules and timezone. When scheduling via API:

1. Read the current **`target` schema** and `cron_pattern` in REST docs.
2. Specify the branch and custom pipeline selector.
3. Verify permissions and pin UTC to avoid DST bugs.
4. POST only in a sandbox after approval, then GET the schedule UUID back.
5. Monitor real executions and handle errors; never treat HTTP `201` as proof a job succeeded.

### 10.5. Do Not Confuse "API Create Schedule" with "API Trigger Pipeline Run"

- `POST /pipelines` requests creating a **run** against a target (branch/commit/custom selector) immediately or per endpoint behavior.
- `POST /pipelines_config/schedules` requests saving **a recurring rule**; it does not mean immediate execution.
- `GET /pipelines_config/schedules/{uuid}/executions` looks up runs associated with a schedule.

API calls can consume build minutes or trigger side effects, so admin scripts must enforce **idempotency**, duplicate schedule prevention, and auditing.

## 11. Security for On-Demand and Scheduled Pipelines

### 11.1. Controlling Who Can Run

Atlassian documentation requires **Write access** to run pipelines manually. Teams should:

- Never grant Write solely so someone can read logs; restrict who can execute jobs.
- Limit which branches can run commands holding powerful secrets.
- Review changes in `bitbucket-pipelines.yml` and scripts invoked by pipelines.
- Use test/sandbox environments for easily triggered custom pipelines.
- Validate runtime inputs/`allowed-values` while **never treating `allowed-values` as an authorization boundary**.
- Deployments require appropriate deployment permissions, branch restrictions, manual approvals, and release owners.

### 11.2. A Scheduled Job Is Not a Deployment Gate

A `daily-sandbox-check` schedule running daily and reporting **Successful** does not automatically prove:

- Open PRs have received all required reviewer approvals.
- `main` branch merge checks are applied and strictly enforced.
- Code was built on the exact commit proposed for merge.
- New artifacts were deployed to staging/production.
- Production users received the new release.

To use periodic job outcomes as release decision inputs, clearly define **validity windows, revisions, environments, and qualifying checks**. CI on an old SHA must never clear new code.

### 11.3. Secrets Management

| Data | Proper Storage | Avoid |
| --- | --- | --- |
| Public sandbox URL | YAML or non-sensitive variable if suitable | Accidentally pointing demo tests at production URLs. |
| Test environment token | Secured repository/deployment variable | Entering via unprotected custom variable. |
| Production API key | Secret manager/deployment variable with least privilege | Putting in `script`, `echo`, or artifacts. |
| Deploy SSH key | Managed secret store/security mechanism | Committing private keys to Git. |
| Test suite selector | Custom variable with `allowed-values` | Letting users enter shell commands executed via `eval`. |

**Secured variables still carry risk if anyone with YAML edit access can make jobs misuse secrets.** Combine code review with execution/deployment permissions rather than relying solely on Bitbucket log masking.

### 11.4. Self-Hosted Runners

Some pipelines use **self-hosted runners** instead of Bitbucket-managed runners. Steps may specify `runs-on` with matching runner labels. Illustrative example **only in environments with configured runners**:

```yaml
pipelines:
  custom:
    qa-runner-check:
      - step:
          name: Check sandbox runner
          runs-on:
            - self.hosted
            - linux
          script:
            - echo "Checking runner availability"
            - uname -a
```

Labels/runtimes must match the runner type created by the org. When a job stays pending too long, check:

- Is the runner **online**, not disabled or offline?
- Do labels match `runs-on`?
- Does the runner have capacity/networking to download dependencies?
- Does the script require overly broad credentials or filesystem permissions?
- Is the runner host patched and isolated across workloads?

**Never use production runners** for untrusted fork PRs or experimental branches just because hosted runners feel slow.

### 11.5. Cost, Resources, and Reliability

Schedules run even when no new commits exist. Creating an hourly schedule for a long test suite can consume substantial build minutes/quotas and saturate runners.

Operational design should include:

- An owner accountable for each schedule and its cost.
- Frequency aligned with real need, not "as often as possible".
- Resource and timeout limits per policy.
- Alerts when runs fail, miss schedules, or stay pending too long.
- Handling for repeated runs, result rollback, and cleanup.
- Schedule reviews whenever repositories/branches are renamed or retired.

## 12. Real-World Scenario: On-Demand and Daily Checkout Checks

### 12.1. Context

The Commerce team manages private repository `acme-lab/checkout-api`. On `main`, every push already runs basic unit tests. However:

- QA sometimes wants to run **regression tests** before demos or right after bug fixes.
- Operations wants **daily sandbox smoke tests**, even when no commits arrive.
- Neither job may automatically deploy to production or use production tokens.
- Release owners need **commit SHA + build number + test results** evidence when evaluating PRs/releases.

**Approach:** Use two separate **custom pipelines**, one parameterized for QA and one for scheduling. There is no need to create extra branches solely for scheduling.

### 12.2. Proposed YAML

```yaml
image: node:22

pipelines:
  branches:
    main:
      - step:
          name: Fast feedback on main
          script:
            - npm ci
            - npm test

  custom:
    qa-on-demand:
      - variables:
          - name: TEST_SUITE
            default: smoke
            allowed-values:
              - smoke
              - regression
      - step:
          name: Test suite chosen by QA
          script:
            - npm ci
            - |
              if [ "$TEST_SUITE" = "regression" ]; then
                npm run test:regression
              else
                npm run test:smoke
              fi

    daily-sandbox-check:
      - step:
          name: Daily sandbox test suite
          script:
            - npm ci
            - npm run test:smoke
            - echo "Verified commit $BITBUCKET_COMMIT"
```

Prerequisites: the real repo must have `test`, `test:smoke`, `test:regression` scripts, network/dependencies, and a compatible Node image. This is an **instructional pattern**, not a guarantee every Node repo will run it unmodified.

### 12.3. Deploying in the Sandbox

1. Developer opens a PR adding the YAML and test scripts; code reviewers evaluate impact.
2. Once `main` has the config, QA opens **Pipelines → Run pipeline → main → qa-on-demand**.
3. QA chooses `TEST_SUITE=regression`, clicks Run, and records the actual commit and run status.
4. Authorized maintainer opens **Pipelines → Schedules → New schedule**.
5. Selects `main`, `daily-sandbox-check`, **daily** frequency, and a team-appropriate window; saves after approval.
6. Inspects the schedule list and actual scheduled runs to verify branch/commit/tests.
7. If tests fail, opens logs to separate code bugs, sandbox data issues, and connectivity errors.
8. Pastes the run/commit link into QA reports without pasting tokens or sensitive input data.

### 12.4. Three Operational Scenarios

| Scenario | Observation | Appropriate Decision |
| --- | --- | --- |
| QA runs `regression` when `main` is at commit A, PASS | Manual run shows SHA A, regression step ran | Report result for A; PR at B needs separate evidence. |
| Next day schedule runs same SHA A yet FAILS | No new code, new run fails | Investigate data, dependencies/network, and flaky tests; don't blame new commits prematurely. |
| `main` advanced to SHA B before schedule window | Scheduled run targets HEAD B | Record exact SHA B; do not call it "retest A". |

### 12.5. Misconceptions That Cause Incidents

A developer sees `daily-sandbox-check` green and assumes all PRs that day are safe to merge. Yet the scheduled run tested `main` at SHA A, while the PR proposes unmerged commit B. **There is no evidence B passed.** Merge checks must rely on CI/reviews matching the PR's revision, never substituting a scheduled run lacking the source/merge-result context.

### 12.6. When a Schedule Must Change

The team changes smoke tests from daily to weekly due to resource usage. Maintainers should:

- Confirm schedule owner and purpose.
- Review current schedules/runs, frequency, build minutes, and QA impact.
- Update/delete the schedule via UI or authorized API.
- Re-read the schedules list and log the change in release/operating records.
- Verify the next run and notify the team if test coverage cadence changed.

Never alter `daily-sandbox-check` into a pipeline running production commands merely because it shares a custom name.

## 13. Troubleshooting: Pipeline Not Running as Expected

| Symptom | Possible Cause | Inspection and Resolution |
| --- | --- | --- |
| Missing Pipelines menu | Feature not enabled, wrong repo, missing permissions, or plan limits | Check Repository settings/Plan and authorized account. |
| `bitbucket-pipelines.yml` has no effect | Wrong filename, wrong folder, invalid YAML, or unpushed | Verify file at **root** on the selected branch. |
| Custom pipeline missing from Run dialog | `custom` misplaced under `pipelines`, or branch lacks config | Check indentation, name, and commit holding YAML. |
| `qa-on-demand` runs on push despite expecting manual-only | Similar config inside `default`/`branches` or another job with same name | Distinguish definitions/triggers and existing schedules. |
| Run pipeline blocked / Run button missing | Missing **Write permission** or policy/plan limit | Verify permissions; never borrow another user's credentials. |
| Cannot select variables in custom run | Missing `variables` or using old YAML/branch | Inspect input definitions in the exact custom pipeline. |
| Entered `TEST_SUITE=regression` yet failed `command not found` | Repo lacks `npm run test:regression` or image lacks tool | Inspect `package.json`, image, and logs. |
| Pipeline ran on unexpected commit | Ran from branch HEAD instead of specific commit | Check `BITBUCKET_COMMIT` and run details; use Commits when reproducing. |
| Newly created schedule not visible | Unsaved, wrong repo, or lacking permission to view schedules | Check right **Pipelines → Schedules**, verify permissions. |
| Schedule dialog has no pipeline to select | Pipeline config absent from target branch's YAML | Commit/merge configuration into target branch. |
| Schedule did not run at exactly 09:00:00 | Service distributes triggers within window; stored in UTC | Check timezone and run window; never treat UI as exact-minute SLA. |
| Schedule shifted one hour after DST | Schedules store UTC without adjusting for DST | Review settings when local clocks change. |
| Schedule ran despite zero pushes | Valid behavior for scheduled pipelines | Record scheduled run and SHA; do not mistake for new push. |
| Run appeared twice for same SHA | Auto trigger + schedule/manual, or retry/other job | Check trigger type, run ID, and config; design idempotency. |
| Run stays `Pending` too long | Runner lacks capacity, offline/disabled, or label mismatch | Check runner status, `runs-on`, quota, and network. |
| Run `Failed` right at `npm ci` | Bad dependency/lockfile/runtime or registry error | Check logs, lockfile, network, and image. |
| Manual step unclickable | Prior step failed, user lacks Write, artifact expired, or run stopped | Inspect step order, status/artifacts, and permissions. |
| `trigger: manual` on first step errors | Invalid configuration | Use **`pipelines.custom`** for manual-only pipelines. |
| Schedule green yet tests insufficient | YAML runs partial tests or older SHA | Read script/test summary and actual commit rather than trusting green color. |
| Pipeline sees empty secret | Variable unconfigured, wrong scope/name, or unavailable in flow | Check secured vars/deployment context; never print tokens in logs. |
| Fork PR exposes variables or is blocked | Policy blocks secrets on untrusted code | Never lower protections; design safe review flow. |
| Pipeline ran yet no release appeared | Job only builds/tests, lacks publish/deploy step | Separate build artifacts, Downloads, and deployments; inspect actual flow. |
| Cannot find historical logs | Run retention, permissions, or wrong repo | Search by build number, SHA, trigger, and contact owner. |

### 13.1. Ordered Inspection Workflow

1. Correct repo/workspace and plan? Is Pipelines enabled?
2. Is `bitbucket-pipelines.yml` at root and present on the **selected branch**?
3. Is the pipeline defined under `custom` or `branches`? Were other triggers added unintentionally?
4. Does the runner user have valid Write access and valid input variables?
5. Was an actual run created? What are build number, trigger, and commit SHA?
6. If scheduled, what are branch, selected pipeline, frequency, UTC conversion, and run window?
7. Is the run pending due to runner/capacity or waiting at a manual step?
8. At which command did the run fail, and do logs contain sensitive data to redact?
9. Do artifacts/test reports exist? Have they expired?
10. After fixing, re-run in sandbox, record evidence links, and notify owners.

Never fix a "schedule didn't run" issue by injecting production tokens or making sensitive runners public.

## 14. Practice Lab: One Manual Pipeline and One Sandbox Schedule

**Lab setup:** Bitbucket Cloud workspace `devops-lab`, repository `checkout-pipelines-practice` with branch `main`. Instructor grants appropriate permissions; if Read-only, complete the design/simulation parts and **do not run or delete live schedules**.

### Part A — Author a Custom Pipeline

1. Create a working branch from `main` per Git workflow.
2. Write `bitbucket-pipelines.yml` at root with custom pipeline `check-on-demand`.
3. The step simply prints `$BITBUCKET_COMMIT` and runs a **harmless** command, e.g., `echo`.
4. Commit the file and open a PR for instructor/code reviewer inspection.
5. Once permitted to push/merge to the lab branch, open **Pipelines → Run pipeline**.
6. Select the right branch and `check-on-demand`; confirm **Run**.
7. Record the run link, SHA, build number, status, and logs.

### Part B — Add Controlled Inputs

1. Add `variables` with `TEST_SUITE` defaulting to `smoke` and allowed values `smoke`, `regression`.
2. Inside the step, **only echo the value** or select permitted test scripts; never use `eval`.
3. Run in sandbox with `smoke`.
4. Run a second time with `regression` if permitted.
5. Compare whether both runs shared the same commit SHA or changed, and which input differed.
6. Explain why **passwords must never be placed** in runtime inputs.

### Part C — Create a Daily Schedule

1. Add custom pipeline `daily-sandbox-check` with an `echo` or lightweight test step.
2. Commit/merge configuration into the sandbox `main` branch per process.
3. Open **Pipelines → Schedules → New schedule**.
4. Select branch `main`, pipeline `daily-sandbox-check`, and **daily** frequency.
5. Pick a time window per lab rules; record local time and converted UTC.
6. Save when permitted; verify the schedule list.
7. Once an actual run executes, verify HEAD SHA, trigger type, and logs; if no run has happened yet, simply record **schedule created, no execution evidence yet**.
8. Do not leave schedules burning build minutes outside lab hours: request instructor/owner approval to delete or disable per procedure.

### Part D — Scenario Analysis

**Scenario 1:** QA runs a custom pipeline on `feature`, whereas the schedule targets `main`. Why can the two runs test different code?

**Scenario 2:** Schedule is set for 09:00 Vietnam time, yet the run starts at 09:37. Is this necessarily a bug?

**Scenario 3:** `main` has automatic `npm test`, custom `qa-on-demand`, and a daily schedule. Why might three runs with the same SHA appear in one day?

**Scenario 4:** A manual step waits weeks for approval and old artifacts vanish. Where should release artifacts be stored, and how is expiration handled?

**Scenario 5:** A run is `Successful`, yet a new SHA was just pushed to the PR. Can merge checks be considered satisfied for the current PR?

### Part E — Practice Report

Learners complete the table:

| Field | Manual Run | Scheduled Run |
| --- | --- | --- |
| Repository | [actual repo] | [actual repo] |
| Pipeline name | [custom name] | [scheduled pipeline name] |
| Branch | [selected branch] | [scheduled branch] |
| Commit SHA | [actual run SHA] | [HEAD SHA at actual run] |
| Trigger type | Manual | Scheduled |
| Run/build number | [link/ID] | [link/ID or none yet] |
| Status | [actual status] | [actual status or not yet run] |
| Steps/tests | [executed commands] | [executed commands] |
| Permissions/secrets | [assessment] | [assessment] |
| Conclusion | [pass/fail] | [pass/fail] |

If no scheduled execution occurred during lab hours, **do not fabricate Successful status**: attach schedule config evidence and note "window not yet reached / no run observed".

### Acceptance Criteria

| Criterion | Passing Evidence |
| --- | --- |
| Trigger understanding | Distinguishes auto, custom, manual step, and schedule. |
| YAML | File at root, valid syntax, clear custom names. |
| Manual execution | Picks right branch/commit/pipeline, records real run ID. |
| Runtime variables | Has `default`/`allowed-values`, contains no secrets. |
| Schedule | Picks branch, pipeline, frequency; understands UTC/window. |
| Revision | Explains and records accurate SHA for manual/scheduled runs. |
| Logs | Inspects steps/test results; never infers PASS from YAML alone. |
| Permissions | Does not bypass Write/branch restrictions/deployment permissions. |
| Lifecycle | Has owner and plan to inspect/disable/delete lab schedule. |

## 15. Checklist for Managers of Manual or Scheduled Pipelines

### 15.1. Before Configuring

- [ ] Defined the **purpose** of manual runs or schedules, avoiding redundant overlap?
- [ ] Correct repository, project, and workspace, with valid YAML on the target branch?
- [ ] Pipeline placed under `pipelines.custom` if it must not auto-run on push?
- [ ] Scripts, dependencies, image, and runtime can execute in the chosen environment?
- [ ] Reviewers inspected YAML changes and executed commands?
- [ ] Checked for side effects and ensured no impact on production data?
- [ ] Running user/bot holds appropriate yet minimal required permissions?
- [ ] Secrets stored in secured variables and never printed to logs?
- [ ] For self-hosted runners, labels/network/capacity and permissions verified?

### 15.2. When Triggering Manually

- [ ] Right pipeline name?
- [ ] Right branch or commit SHA under test?
- [ ] Input variables hold valid values, not credentials?
- [ ] Operator holds **Write access** per policy?
- [ ] Newly created run has expected ID/commit/trigger?
- [ ] Results checked via **steps/logs**, not just green status?
- [ ] If manual step exists, prior steps and artifact validity verified?

### 15.3. When Creating a Schedule

- [ ] Selected the right branch and a pipeline present in that branch's YAML?
- [ ] Hourly/daily/weekly frequency matches workload and quota?
- [ ] Compared local time to UTC and accounted for non-adjusting DST?
- [ ] Avoided promising exact-minute execution within a trigger window?
- [ ] Assigned an owner monitoring **actual runs**, not just the schedule creator?
- [ ] Alerts configured for failed/pending/missed runs?
- [ ] Process exists to disable/delete unused schedules and handle in-flight runs?
- [ ] Mitigated overlap, duplicate side effects, and coordination with other CI?

### 15.4. After Execution

- [ ] Recorded repo, pipeline name, trigger, branch, **SHA**, build number, and timestamp?
- [ ] Tests/scans actually covered the required scope?
- [ ] Logs, artifacts, and test reports free of sensitive data?
- [ ] Differences between PR, `main`, and scheduled HEAD runs understood?
- [ ] If used for release, revision and merge checks cross-verified?
- [ ] Avoided conflating "run successful" with "deployed to production" or "all users updated"?
- [ ] On failures, tracked owner, root cause, and evidence rather than retrying blindly?

## 16. Self-Check Questions

**1. What is `pipelines.custom` used for?**  
Defines pipelines that do not run automatically on push; they can be started manually, scheduled, or invoked via supported explicit trigger mechanisms.

**2. Does `trigger: manual` make an entire pipeline manual-only?**  
No. It pauses a single step/stage waiting for human continuation inside an already-started pipeline; it cannot be the first step/stage.

**3. How do you create a pipeline that runs only when QA clicks a button?**  
Define it under `pipelines.custom` and use Run pipeline on the appropriate branch/commit; do not attach a schedule unless periodic runs are desired.

**4. Where can a pipeline be triggered manually?**  
From **Pipelines**, **Branches**, or **Commits** in Bitbucket Cloud, following supported UI flows and permissions.

**5. What permission does a user need to run a pipeline manually?**  
Per Atlassian, **Write permission** on the repository is required; deployment environments also have separate policies.

**6. Does adding `custom` to YAML automatically create a schedule?**  
No. Schedules must be configured via **Pipelines → Schedules → New schedule** or the appropriate REST API.

**7. Which common intervals does the UI Schedule screen support?**  
Per Atlassian documentation: **hourly, daily, weekly**. API-created schedules can use Cron patterns.

**8. Which commit does a schedule run on?**  
The **HEAD commit of the selected branch** at scheduled run time, not a frozen SHA from when the schedule was created.

**9. Why can a schedule run even without new commits?**  
Because schedules are time-based triggers, independent of push triggers; they can re-test the same SHA under updated external conditions.

**10. Why might a schedule set for 09:00 not run at exactly 09:00:00?**  
Because Bitbucket can start the job at any point inside the chosen time window to spread system load.

**11. Which timezone does Bitbucket store UI schedules in?**  
Per Atlassian, users choose local time, yet schedules are stored in **UTC** and do not automatically adjust for DST.

**12. If `main` does not yet list the desired pipeline name, what should you do?**  
Check YAML on `main`, fix/merge config via PR, and re-select the branch/pipeline; do not rely on YAML existing only on a feature branch.

**13. How does a custom pipeline receive inputs?**  
Declare `variables` with `name` and optional `default`, `allowed-values`, and `description` beneath the custom pipeline.

**14. Why should tokens never be entered into custom runtime variables?**  
Because runtime inputs are not a secret store and may leak via UI/scripts/logs; use secured variables and restrict permissions.

**15. What is the difference between `BITBUCKET_COMMIT` and `BITBUCKET_BRANCH`?**  
`BITBUCKET_COMMIT` identifies the exact revision, while `BITBUCKET_BRANCH` represents the branch name when available in run context. For test traceability, record the SHA rather than branch name alone.

**16. Does a Successful run prove the current PR meets merge requirements?**  
No. You must verify test scope, run SHA, approvals, merge checks, and branch restrictions per policy.

**17. Why can a pipeline containing a `trigger: manual` step still start automatically on push?**  
Because the pipeline sits under an automatic `branches`/`default` rule; only the downstream manual step pauses for human continuation.

**18. After waiting many days at a manual step, what problem can artifacts encounter?**  
Artifacts may expire per retention limits (Atlassian notes 14 days for manual steps relying on artifacts); use long-term release storage to retain artifacts.

**19. Can a scheduled pipeline and a manual pipeline run on the exact same SHA?**  
Yes. They are two independent runs sharing a revision at different times/triggers; design idempotency if side effects exist.

**20. If a scheduled run stays pending because a runner is offline, how should you respond?**  
Inspect runner status, `runs-on` labels, capacity/network, and permissions; never switch to production runners or open secret scopes.

**21. Which REST API endpoint lists schedules?**  
`GET /2.0/repositories/{workspace}/{repo_slug}/pipelines_config/schedules`; distinguish from `GET /pipelines` which lists runs.

**22. Why shouldn't a custom pipeline on an arbitrary branch automatically deploy to production?**  
Because users permitted to run/edit YAML or branch/fork code could trigger jobs holding powerful credentials; require deployment permissions, branch controls, reviewers, and release approvals.

**23. When a scheduled run fails, can you assume Bitbucket automatically retries until it passes?**  
No. Do not rely on any default infinite retry; inspect run history, retry policies, alerts, and handle controllably.

**24. Why record both build number and SHA in QA reports?**  
To distinguish runs sharing a name/branch and verify the exact revision, environment, and test suite evaluated.

## References

1. [Scheduled and manually triggered pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/) — Custom pipelines, running from Pipelines/Branches/Commits, manual steps, and schedule configuration.
2. [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/) — `default`, `branches`, `custom`, manual runtime variables, `allowed-values`.
3. [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — `trigger: manual`, step/stage order, run conditions, artifact retention.
4. [Configure your first pipeline — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/) — Creating YAML, enabling Pipelines, and basic setups.
5. [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — Secured variables, workspace/repository/deployment scopes, variable precedence.
6. [View your pipeline — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/) — Run history, filters, statuses, logs, and test info.
7. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — Creating runs, listing schedules, creating/editing/deleting schedules, executions, and permissions.
8. [Bitbucket Cloud runners troubleshooting — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/) — Runner status, labels, and logs.
9. [Troubleshooting Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-bitbucket-pipelines/) — Build, dependency, cache, artifact, trigger, and resource errors.

## Summary

To create a **manual** pipeline, define a **custom pipeline** under `pipelines.custom` in `bitbucket-pipelines.yml`, commit to the target branch, and use **Run pipeline** with a valid branch/commit, pipeline name, and inputs. A **manual step** with `trigger: manual` only pauses one step inside an already-started pipeline and **cannot be the first step**. To run **on a schedule**, configure it in **Pipelines → Schedules**, choose branch/pipeline/frequency, and remember Bitbucket runs on **branch HEAD**, stores schedules in **UTC**, may start anywhere inside the chosen **time window**, and creates runs in addition to other triggers. Every run must be verified by **commit SHA, build number, logs, and test results**, paired with Write access control, secured variables, runners, branch restrictions, code reviews, and merge checks. Proper automation lets teams run periodic checks, reproduce defects, and coordinate Bitbucket releases **with control, resource efficiency, and traceability**.
