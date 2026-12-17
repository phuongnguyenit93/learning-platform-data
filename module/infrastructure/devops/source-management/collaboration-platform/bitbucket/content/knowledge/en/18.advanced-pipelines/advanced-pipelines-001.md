# Organizing Steps, Stages, and Parallel Steps

When a pull request (PR) into a Bitbucket repository contains many changes, a pipeline that only runs two commands—`npm ci` and `npm test`—quickly becomes difficult to manage. A team wants to **build once**, run **independent checks in parallel** to reduce wait time, then **aggregate the results**, and only when ready allow a controlled **staging** group of steps to run. In Bitbucket Pipelines, the three structures commonly used for this design are **`step`**, **`stage`**, and **`parallel`**. They solve different problems rather than being three interchangeable ways to write the same thing.

This lesson belongs to the **Advanced Pipelines** chapter of the **COLLABORATION_BITBUCKET** module: collaborating on development across workspaces, Git repositories, permissions, branches, PRs, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls for team-based code changes and releases. The guidance applies to **Bitbucket Cloud Pipelines**; the examples are based on **Docker steps** running on Cloud infrastructure or a Linux Docker runner. On Linux Shell, Windows, or macOS runners, commands may execute directly on the host with different isolation characteristics. Workspace, repository, and project names in this lesson are hypothetical.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish sequential steps, stages that group steps, and parallel groups that run concurrently.
2. Diagram the **build → parallel checks → aggregate → deployment approval** flow along with its wait points.
3. Write valid YAML syntax for `- step:`, `- stage:`, `- parallel:`, and `steps:` at each level.
4. Understand the limitations: **stages cannot contain parallel groups**, **parallel stages are not supported**, and a step inside a stage cannot trigger `manual` individually.
5. Distinguish stage-level shared configuration, stage-level `trigger: manual`, and `deployment: staging`.
6. Pass artifacts from an earlier step to parallel branches and collect artifacts after the group completes.
7. Use `BITBUCKET_PARALLEL_STEP` and `BITBUCKET_PARALLEL_STEP_COUNT` to shard a test suite, and understand `fail-fast`.
8. Analyze execution time, build minutes, concurrency limits, and how to avoid race conditions.
9. Handle stage failures, a failing step in a parallel group, deployment locks, and policy-compliant reruns.
10. Build a hands-on sandbox pipeline without performing real deployments, monitor execution progress, and answer review questions.

## 2. Comparing `step`, `stage`, and `parallel`

| Component | Definition | How child steps run | Use cases |
| --- | --- | --- | --- |
| **`step`** | Execution unit with its own `script`, image, logs, and status. | Commands in `script` run sequentially within **one** step. | Install/test/build, produce artifacts, run scanners. |
| **`stage`** | Group of **one or more sequential steps** that can share group-level attributes. | **Steps inside a stage run one after another**, not concurrently. | Build-and-Test grouping, sequence of operations targeting the same staging environment, manual approval for **the entire stage**. |
| **`parallel`** | Group of independent steps that can run concurrently. | Steps in the group are scheduled at the same time; the next element **waits for the entire group to finish** according to failure rules. | Sharding unit tests, running lint and SAST, testing multiple independent areas. |

**Key mindset:** `stage` organizes shared logic/policies and is especially useful with **deployment environments**; `parallel` focuses on reducing wait time when tasks **do not depend on each other's intermediate results**. These two constructs are **sibling elements in pipeline YAML** and cannot be nested inside one another.

```mermaid
flowchart TD
    A["Commit / PR event"]
    B["Stage Prepare<br/>Step 1: Validate<br/>Step 2: Build"]
    C["Parallel group"]
    D["Step: Unit tests A"]
    E["Step: Unit tests B"]
    F["Step: Security scan"]
    G["Step: Collect results"]
    H["Manual Stage: Review staging"]
    I["Step 1: Verify artifacts"]
    J["Step 2: Record approval"]
    A --> B --> C
    C --> D
    C --> E
    C --> F
    D --> G
    E --> G
    F --> G
    G --> H --> I --> J
```

The diagram shows the **logical flow**. The arrows from the parallel steps to the aggregation step represent a **barrier**: the aggregation step starts only after the parallel group finishes according to the configured rules, not immediately when the fastest step completes.

## 3. Reviewing `bitbucket-pipelines.yml` Structure

The configuration file is placed at the **root of the Git repository**. Pipelines must be enabled for the repository, and a trigger must match for Bitbucket to start a pipeline run. Here is an example of a simple sequential flow:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Check repository
        script:
          - test -f bitbucket-pipelines.yml
    - step:
        name: Print revision
        script:
          - 'echo "Commit: $BITBUCKET_COMMIT"'
```

The second step starts after the first step succeeds; on the Docker runtime, the two steps use **separate containers**. Temporary files created in the first container do not automatically transfer to the next container. Shared mechanisms such as `artifacts`, `caches`, variables, or external storage are used to pass only the required data.

### 3.1. YAML Hierarchy: Placing Blocks at the Right Level

```text
pipelines:
  default:                 # list of pipeline elements
    - step: ...            # sequential step
    - stage:               # sequential group
        name: ...
        steps:
          - step: ...
          - step: ...
    - parallel:            # concurrent group at the same level
        steps:
          - step: ...
          - step: ...
    - step: ...            # runs after the parallel group
```

Exact indentation is critical: `- step:` under `stage.steps` belongs only to that stage; `- step:` under `parallel.steps` belongs to that parallel group; `- step:` at the same level as `- stage:` is the next pipeline element.

## 4. Sequential Steps: Execution Boundaries and Data Dependencies

A sequential pipeline often includes **Prepare**, **Build**, and **Test** steps. A later step may need the output of an earlier step:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Generate metadata
        script:
          - mkdir -p shared
          - 'printf "commit=%s\n" "$BITBUCKET_COMMIT" > shared/commit.txt'
        artifacts:
          - shared/**

    - step:
        name: Read metadata
        script:
          - test -s shared/commit.txt
          - cat shared/commit.txt
```

Without `artifacts`, the subsequent step is not guaranteed to see `shared/commit.txt`. This fact is fundamental for parallel groups: if two concurrent branches both need an output, that output must be produced **before the group** (or stored in controlled external storage)—not placed in one parallel branch while hoping another branch can read it at the right moment.

### 4.1. When should you **not** split into multiple steps?

- Two commands need to share a single process or background server that only lives for the duration of the current step.
- A task is very small, and each new step adds startup, clone, and image overhead.
- Steps need to share filesystem state without a clear artifact contract.
- Splitting forces secrets or sensitive intermediate data to be passed via artifacts insecurely.

Conversely, splitting steps makes logs, timeouts, resource allocation, and responsibilities clearer—especially when testing an independent area.

## 5. Stage: Grouping Steps with a Shared Purpose

A `stage` creates **a named sequential group of execution steps** with shared attributes. It is not a shared container: each Docker step inside a stage still runs in its own isolated container/environment.

### 5.1. Basic Stage with Two Steps

```yaml
image: alpine:3.20

pipelines:
  default:
    - stage:
        name: Validate repository
        steps:
          - step:
              name: Check pipeline file
              script:
                - test -f bitbucket-pipelines.yml
          - step:
              name: Show commit
              script:
                - 'echo "Validated: $BITBUCKET_COMMIT"'
```

Execution order: Bitbucket starts the stage; the **Check pipeline file** step runs and finishes, and only then does **Show commit** begin. If the first step fails under default error handling, the stage/pipeline does not continue as if it had succeeded.

**Do not assume a stage runs in a single container:** Shell state such as `export VAR=...`, files not declared as artifacts, and processes from the first step **do not automatically carry over** to the next step in the stage.

### 5.2. Stages and Deployment Environments

A stage is especially useful when multiple steps belong to **the same deployment**:

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Prepare package
          script:
            - mkdir -p dist
            - 'echo "placeholder build" > dist/summary.txt'
          artifacts:
            - dist/**

      - stage:
          name: Review staging readiness
          deployment: staging
          trigger: manual
          steps:
            - step:
                name: Check package
                script:
                  - test -s dist/summary.txt
            - step:
                name: Record smoke check
                script:
                  - 'echo "Sandbox check only; no deployment performed"'
```

This example **does not deploy a real application**; it demonstrates setting `deployment: staging` at the **stage level**, causing the steps inside the stage to share the same deployment context (environment-scoped variables, permissions, and environment locking if configured). Placing `trigger: manual` on the **stage** requires an authorized user to confirm **the entire group**, rather than placing manual triggers on child steps.

In a real repository, the `staging` deployment environment must be configured in Bitbucket, and actual deployment steps require appropriate credentials, scripts, and permissions. Do not treat the `echo` in this example as a successful deployment.

### 5.3. `deployment` and `environment` Are Not Identical

Bitbucket Cloud supports options for setting an environment context on a stage. Key differences:

| Stage attribute | Purpose | Effect to understand |
| --- | --- | --- |
| `name` | Names the group in the Pipelines UI. | Does not grant or enforce permissions on its own. |
| `steps` | List of sequential steps. | Each step still maintains its own logs and status. |
| `deployment` | Associates the group with a **deployment environment**. | Steps become deployment steps with locking, deployment variables/permissions, and tracking on the Deployments dashboard. |
| `environment` | Sets a shared **environment context** for the stage where supported. | Shares environment variables and permissions; does not equate to performing a deployment. |
| `trigger: manual` | Requires a user to trigger the entire stage. | Cannot be placed on child steps or on the first element of a pipeline. |
| `condition` | Runs the entire stage conditionally. | Individual conditional steps cannot be placed inside a stage. |
| `on-fail` | Defines stage failure handling within supported limits. | Must not be used to silently bypass critical security checks. |

When an attribute is set at the stage level, child steps **cannot override that attribute**. If you need two different deployment environments, design **two separate stages** or separate steps rather than setting `deployment: staging` on a stage and trying to override `deployment: production` on a child step.

### 5.4. Why Are Deployment Stages Useful?

- Groups deploy, smoke test, and health verification steps for **the same environment** into one logical unit.
- Shares **deployment variables** across steps, avoiding configuration duplication.
- Holds the **deployment lock** across multiple steps so another pipeline cannot modify the same environment mid-flight.
- Tracks history in **Deployments** and pinpoints which step failed.
- Supports conditional reruns or redeployments rather than arbitrarily re-invoking a single step based on stale state.

**Rerun limitations:** Artifacts must still be valid (unexpired), and an incomplete deployment stage step can only be rerun under Bitbucket rules if no newer deployment to the same environment has occurred. Never rerun an old step from stale artifacts to overwrite a newer deployment.

## 6. Stage Structural Constraints: What **Cannot** Be Nested

Atlassian's **Stage options** documentation explicitly states:

1. **Parallel stages are not supported.**
2. **Stages cannot contain parallel groups.**
3. **Stages cannot contain steps with `trigger: manual`**, though the stage itself may have `trigger: manual`.
4. **Stages cannot contain steps with their own `condition`**, though the stage itself may have a `condition`.
5. **Disabling artifact downloads** inside a stage is not supported under current constraints.
6. Child steps **cannot override** attributes of the same name already defined on the stage.
7. Step limit per stage: **10 on Free**, **100 on Standard/Premium**, while still subject to the overall pipeline step limit.

### 6.1. Invalid Example: `parallel` Nested Inside `stage`

```yaml
# INVALID — not supported on Bitbucket Cloud
pipelines:
  default:
    - stage:
        name: Tests
        steps:
          - parallel:
              steps:
                - step:
                    script:
                      - echo "A"
                - step:
                    script:
                      - echo "B"
```

If you want two tests to run concurrently, **move the `parallel` group to the same pipeline level as `stage`**:

```yaml
image: alpine:3.20

pipelines:
  default:
    - stage:
        name: Prepare inputs
        steps:
          - step:
              name: Validate repository
              script:
                - test -f bitbucket-pipelines.yml

    - parallel:
        steps:
          - step:
              name: Test A
              script:
                - echo "Independent test A"
          - step:
              name: Test B
              script:
                - echo "Independent test B"
```

**Design tip:** Want to label a parallel group as "Test" like a stage? Treat the `parallel` group as **an independent testing block**, give each step a clear name, and document the grouping in technical docs—**do not try to nest a stage** in violation of the schema.

### 6.2. Invalid Example: Manual Step Inside a Stage

```yaml
# INVALID — trigger manual on a child step inside a stage
pipelines:
  default:
    - stage:
        name: Gated stage
        steps:
          - step:
              name: Pause here
              trigger: manual
              script:
                - echo "Needs confirmation"
```

**Fix:** Place `trigger: manual` at the **stage level** and ensure the stage is not the first element of the pipeline:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Build prerequisite
        script:
          - echo "Ready"
    - stage:
        name: Manually approved checks
        trigger: manual
        steps:
          - step:
              name: Confirm artifact
              script:
                - echo "Approval received"
```

## 7. `parallel`: Running Independent Steps Concurrently

`parallel` groups steps that can run at the same time to reduce **elapsed time**. It **does not** merge them into one container. Each step keeps its own environment, logs, exit status, and artifacts.

### 7.1. Simple Pattern

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Prepare
        script:
          - echo "Prepared"

    - parallel:
        steps:
          - step:
              name: Validate YAML
              script:
                - test -f bitbucket-pipelines.yml
          - step:
              name: Read Git commit
              script:
                - 'echo "SHA: $BITBUCKET_COMMIT"'

    - step:
        name: Completed checks
        script:
          - echo "Parallel group completed successfully"
```

The **Completed checks** step runs only after the `parallel` group completes successfully according to the failure strategy. If a step turns red under default behavior, the pipeline does not automatically continue as though everything passed.

### 7.2. Parallel Does Not Guarantee "Starting in the Same Millisecond"

Bitbucket may start steps in the same group around the same time, but **actual scheduling** is affected by queuing, the workspace's concurrent step allowance, image pull duration, Git clone time, and runner availability. Even in a parallel group, step B may start later than step A. Therefore, **never design timing-based dependencies** or assume B will read a file just created by A.

### 7.3. Sharding a Test Suite Using Parallel Indexes

Inside each step belonging to a parallel group, Bitbucket provides the following variables:

- `BITBUCKET_PARALLEL_STEP`: **0-based** step index.
- `BITBUCKET_PARALLEL_STEP_COUNT`: **total number of steps in the group**.

Example in bash/sh for an application that has a `ci/run-shard.sh` script:

```yaml
image: node:22-bookworm

pipelines:
  pull-requests:
    "**":
      - parallel:
          steps:
            - step:
                name: Test shard 1
                script:
                  - npm ci
                  - sh ./ci/run-shard.sh
            - step:
                name: Test shard 2
                script:
                  - npm ci
                  - sh ./ci/run-shard.sh
            - step:
                name: Test shard 3
                script:
                  - npm ci
                  - sh ./ci/run-shard.sh
```

The script assumes `ci/run-shard.sh` reads `BITBUCKET_PARALLEL_STEP` and `BITBUCKET_PARALLEL_STEP_COUNT` and **partitions tests deterministically**. All three steps execute the same script but receive different index values.

**Do not multiply test execution by three** by running the entire suite in all three steps. If the script does not yet implement sharding, the example above simply duplicates tests and wastes resources.

### 7.4. Illustrating Deterministic Sharding

Suppose there are 12 test suites numbered 0–11 and three steps; partition by modulo:

```text
shard index 0: 0, 3, 6, 9
shard index 1: 1, 4, 7, 10
shard index 2: 2, 5, 8, 11
```

A simple rule is **test index % total shards = BITBUCKET_PARALLEL_STEP**. In practice, balance shards by historical execution time and avoid splitting two tests that share the same database or test resource without isolation.

## 8. Artifacts and Caches in Parallel Groups

### 8.1. Artifacts Produced **Before** `parallel`

A build step produces `dist/**`, and then two parallel checks need to read the same output:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Create shared package
        script:
          - mkdir -p dist
          - 'echo "build from $BITBUCKET_COMMIT" > dist/build.txt'
        artifacts:
          - dist/**

    - parallel:
        steps:
          - step:
              name: Check package A
              script:
                - test -s dist/build.txt
          - step:
              name: Check package B
              script:
                - grep -q "build from" dist/build.txt
```

Both steps in the group can **download artifacts from the step preceding the group**. This is **different** from one parallel branch reading an artifact newly created by a sibling branch inside the same group.

### 8.2. Artifacts Produced **Inside** `parallel`

```yaml
image: alpine:3.20

pipelines:
  default:
    - parallel:
        steps:
          - step:
              name: Checks A
              script:
                - mkdir -p results/a
                - echo PASS > results/a/summary.txt
              artifacts:
                - results/a/**

          - step:
              name: Checks B
              script:
                - mkdir -p results/b
                - echo PASS > results/b/summary.txt
              artifacts:
                - results/b/**

    - step:
        name: Aggregate
        script:
          - cat results/a/summary.txt
          - cat results/b/summary.txt
```

After the parallel group, the **Aggregate** step can receive the **combined artifacts** from the steps that exported files. **While** the group is running, Checks B cannot rely on artifacts being created by Checks A.

### 8.3. Avoiding Artifact Path Collisions

If two parallel steps both write `results/report.json` and declare the same artifact path, merging the artifacts causes a **path conflict**. According to Cloud documentation, for any colliding file path, the value from **the step appearing later in the YAML** wins; this **does not mean** the faster step or the step that finishes last wins.

Therefore:

- Use separate directories such as `results/unit/`, `results/integration/`, and `results/security/` for each step.
- If a single aggregated report is needed, generate it in a **sequential step after `parallel`**.
- Do not let multiple concurrent steps overwrite the same object/key in external storage without locking or versioning.
- Prevent artifacts from containing secrets, tokens, keys, or customer data.

### 8.4. Caches Do Not Replace Artifacts

**Artifacts:** transfer meaningful build outputs between steps **within a pipeline**.  
**Caches:** speed up dependency installation across steps/runs; they can miss, expire, or be invalidated.

Caches are not a synchronization mechanism between parallel steps. If two steps share a cache key, do not rely on it to exchange files being written by another concurrent step. Every step should still function properly even when the cache is empty.

## 9. Failure Handling in `parallel`: `fail-fast` and `on-fail`

### 9.1. How Does `fail-fast` Work?

By default, `fail-fast: false`: when one step fails, other parallel steps **can continue to completion**, allowing full results to be collected. However, the pipeline is still marked failed if a required step fails under default policy.

With `fail-fast: true` on the group, when one step fails, Bitbucket can **forcibly stop** the remaining running steps in the group to save time and resources:

```yaml
image: alpine:3.20

pipelines:
  default:
    - parallel:
        fail-fast: true
        steps:
          - step:
              name: Validate syntax
              script:
                - test -f bitbucket-pipelines.yml
          - step:
              name: Test input
              script:
                - test -s bitbucket-pipelines.yml
```

**Do not confuse this:** `fail-fast: true` is not a requirement that "all steps must pass"; it controls **early termination of remaining running steps** when an error occurs. The default mode can still fail the overall pipeline while letting sibling steps run to completion.

### 9.2. Overriding on a Single Step in the Group

When a group has `fail-fast: true`, Bitbucket supports setting `fail-fast: false` on a specific step so that step continues running even if another step fails:

```yaml
image: alpine:3.20

pipelines:
  default:
    - parallel:
        fail-fast: true
        steps:
          - step:
              name: Critical unit tests
              script:
                - test -f bitbucket-pipelines.yml
          - step:
              name: Collect diagnostics
              fail-fast: false
              script:
                - echo "Collecting non-sensitive diagnostics"
```

However, if **the Collect diagnostics step itself** fails and normal error handling applies, the pipeline status can still be affected. `fail-fast: false` **does not automatically mark a failure as ignored**.

### 9.3. `on-fail` Differs from `fail-fast`

Bitbucket Cloud provides the `on-fail` option for certain steps, parallel groups, or stages:

| Configuration | Meaning | Risk if misused |
| --- | --- | --- |
| `strategy: fail` | Failure stops/fails the workflow by default. | Appropriate for critical tests. |
| `strategy: retry` | Automatically retries the step up to `maxRetryCount` within allowed limits. | Masks flaky tests or multiplies side effects if the step is not idempotent. |
| `strategy: ignore` | The step may display Failed, but the overall pipeline continues. | **Dangerous** if applied to mandatory SAST or unit tests. |
| `fail-fast: true` | Stops remaining running parallel steps when one step fails. | May lose logs/test results from unfinished steps. |

According to the Step options documentation, `on-fail: strategy: retry/ignore` **is incompatible with `fail-fast`** on the same step or on other steps in the same parallel group. **Do not combine both** expecting semantics that both auto-retry and immediately abort the entire group.

Example of a step with retry (in a **sequential** pipeline, without `fail-fast`):

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Retryable external check
        on-fail:
          strategy: retry
          maxRetryCount: 2
        script:
          - test -f bitbucket-pipelines.yml
```

Use retry only if the step is **safe to rerun** and failures are likely transient. Do not automatically retry operations that create releases/tags or modify production without idempotency checks.

### 9.4. Why Distinguish Infrastructure Errors from Test Failures?

If unit tests fail due to a code bug, the pipeline should normally **fail** and the code should be fixed. If an external dependency registry times out, bounded retry may be considered. If a security scanner fails to execute, **it must never be marked Passed** simply because no report was produced. CI acting as a merge gate must preserve failure signals so PRs are properly reviewed.

## 10. Runtime, Build Minutes, and Concurrency

Running in parallel generally reduces **user wait time**, but does not always reduce cost.

### 10.1. Approximate Calculation Example

Suppose there is a 2-minute preparation step followed by three independent test suites taking 4, 6, and 5 minutes respectively:

| Structure | Estimated wait time | Estimated total step duration |
| --- | ---: | ---: |
| Sequential: Prepare → A → B → C | 2 + 4 + 6 + 5 = **17 minutes** | **17 minutes** |
| Prepare → parallel(A,B,C) | 2 + max(4,6,5) = **8 minutes** | **17 minutes** |

This is an **idealized model**, excluding container startup, cloning, cache downloads, build queuing, or runner limits. Bitbucket bills build minutes based on step duration; parallelism reduces elapsed wall-clock time without automatically reducing total build minutes.

### 10.2. Workspace and Pipeline Limits

According to current Parallel step options documentation:

- A single **pipeline** can have at most **100 steps**, including steps inside parallel groups.
- A single **stage** can have at most 10 steps on Free and 100 steps on Standard/Premium.
- Total concurrent steps across a workspace **depends on the plan**. Current docs list up to 10 on Free and up to 600 concurrent steps across multiple pipelines on Standard/Premium; steps exceeding the threshold can fail.
- Parallel groups are also subject to environment restrictions: **deployment environments within the same parallel set must be of the same type** (for example, all test environments)—never mix test and production in one group.

Numbers and plan policies can change; verify current documentation and workspace plan limits before designing hundreds of concurrent branches.

### 10.3. When Can Parallelism Slow Things Down?

- Every step must clone source, pull the image, and install dependencies separately.
- All steps contend for the same test database or API, causing test race conditions.
- Runners or databases become saturated; increasing parallelism yields no extra throughput.
- Build minutes increase because the entire suite runs repeatedly instead of actually sharding.
- Large artifacts from every branch slow down uploads and downloads.
- Steps produce conflicting cache updates or write to shared external state.

**Proper optimization:** Measure each test/step duration, balance shards evenly, prepare shared artifacts before the group, isolate test data, set sensible concurrency bounds, and avoid running parallel deployments to the same environment without coordination controls.

## 11. Manual Stages and Deployment Controls

### 11.1. Conditions for Manual Triggers

According to Stage options:

- `trigger: manual` is placed on a **stage** or an eligible sequential step—**never** on a step inside a stage.
- **The first element of a pipeline cannot be a manual step or stage.** If the entire pipeline should be triggered manually, use a **`custom` pipeline**.
- Manual steps/stages run **in sequence** only after the preceding element has succeeded.
- The user triggering it needs **Write permission** on the repository; deployment permissions may restrict this further.
- A manual stage waits for UI input; it does not run automatically just because prior steps passed.
- Artifacts typically have a **14-day** retention window; if a manual stage depends on expired artifacts, it cannot proceed using the old run.

### 11.2. Deployment Safety Requires More Than a Manual Gate

On **Bitbucket Cloud Premium**, deployment permissions can restrict which users or branches may deploy. Use `deployment: staging` or `deployment: production` for the corresponding environment and observe the **test → staging → production** type ordering in the pipeline. A manual gate alone **does not replace** PR reviews, branch restrictions, approvals, security testing, or credential controls.

For a **deployment stage**, Bitbucket can hold the environment lock across all steps of the stage, preventing another pipeline from deploying to the same environment between Deploy and Smoke Test. If another pipeline attempts to deploy to the same environment while a deployment is in progress, it may pause/wait under product concurrency rules.

### 11.3. Reruns and Stale State

When a deployment stage fails:

1. Identify which **step** failed and which artifacts are being used.
2. Check whether a newer deployment to the same environment has already taken place.
3. Only **rerun incomplete steps** if Bitbucket permits and artifacts are still valid.
4. If redeploying a previously successful stage is necessary, follow the **rerun entire stage** workflow and approval requirements.
5. Never manually edit deployment records or use an Admin token to bypass locks.

If a waiting manual stage has expired artifacts or no longer matches the current commit, run a fresh pipeline with verified commits and artifacts.

## 12. Sandbox-Ready Pipeline Combining `step`, `stage`, and `parallel`

This is an **end-to-end** example for a test repository that only needs `bitbucket-pipelines.yml`. It intentionally makes no external network calls, requires no Node.js, performs no deployments, and contains no secrets. It uses `alpine:3.20` so learners can focus on execution flow.

```yaml
image: alpine:3.20

pipelines:
  default:
    - stage:
        name: Prepare inputs
        steps:
          - step:
              name: Check repository
              script:
                - test -f bitbucket-pipelines.yml
                - 'echo "Pipeline commit: $BITBUCKET_COMMIT"'

          - step:
              name: Create shared metadata
              script:
                - mkdir -p shared
                - 'printf "sha=%s\n" "$BITBUCKET_COMMIT" > shared/commit.txt'
                - test -s shared/commit.txt
              artifacts:
                - shared/**

    - parallel:
        fail-fast: true
        steps:
          - step:
              name: Validate metadata copy A
              script:
                - test -s shared/commit.txt
                - mkdir -p results/a
                - echo PASS > results/a/status.txt
              artifacts:
                - results/a/**

          - step:
              name: Validate metadata copy B
              script:
                - test -s shared/commit.txt
                - mkdir -p results/b
                - echo PASS > results/b/status.txt
              artifacts:
                - results/b/**

    - step:
        name: Aggregate checks
        script:
          - test -s results/a/status.txt
          - test -s results/b/status.txt
          - grep -qx PASS results/a/status.txt
          - grep -qx PASS results/b/status.txt
          - echo "Both independent checks passed"

    - stage:
        name: Manual final inspection
        trigger: manual
        steps:
          - step:
              name: Inspect the commit
              script:
                - test -s shared/commit.txt
                - cat shared/commit.txt

          - step:
              name: Finish sandbox exercise
              script:
                - echo "No deployment or release has happened"
```

### 12.1. Explaining the Structure

1. **Stage Prepare inputs** contains two sequential steps: checking inputs and then producing the `shared/commit.txt` artifact.
2. **Parallel group** contains two independent steps; both read the `shared/**` artifact exported by the preceding stage.
3. Each branch writes its own file `results/a/status.txt` or `results/b/status.txt` to avoid overwrites.
4. **Aggregate checks** starts only after both branches succeed; it receives artifacts from both branches and verifies the results.
5. **Manual final inspection** runs only when an authorized user triggers it after the preceding steps pass; the two child steps inside the stage still run sequentially.
6. The end of the example **performs no deployment**. It demonstrates `manual` at the stage level rather than granting release permissions.

### 12.2. What Is Shared and What Is Not Shared?

| Data | Producing step/block | Who can use it? | Mechanism |
| --- | --- | --- | --- |
| `shared/commit.txt` | Stage Prepare | Both parallel steps and subsequent steps | **Artifact from earlier step**. |
| `results/a/status.txt` | Parallel step A | Aggregate and later steps (not B while B is running) | **Artifact A**. |
| `results/b/status.txt` | Parallel step B | Aggregate and later steps (not A while A is running) | **Artifact B**. |
| `export TEMP=x` if added in A | Step A | Only A by default | Step-local shell variable. |
| Files not declared as artifacts | Step containing the file | Not automatically visible in later steps | Independent containers. |
| Environment deployment variables | Stage with matching deployment context | Steps within the authorized context | Bitbucket environment/permission configuration. |

### 12.3. Adapting This into a PR Pipeline

The example above uses `pipelines.default` so learners only need to push a sandbox branch. Once tested, the exact same list of steps/stages/parallel blocks can be moved to **`pipelines.pull-requests."**"`** for PR checks, keeping the following in mind:

- A push to a source branch with an Open PR can trigger **both a branch/default pipeline and a PR pipeline** if definitions overlap.
- PR pipelines have their own source/destination merge context; build status must attach to the exact commit evaluated by merge checks.
- Do not place **manual production deployment** in pipelines running on unreviewed PR code.
- Branch restrictions and merge checks govern when a PR is allowed to merge.

## 13. Hands-On Lab: Measuring Order, Verifying the Barrier, and Handling Failures

### 13.1. Preparation

Use a sandbox repository where you have Write access, such as `acme-eng/pipeline-advanced-lab`. Before editing YAML, confirm no production deployment pipeline depends on that file. Each learner should work on a separate branch such as `feature/ci-stage-parallel-demo`.

1. Enable Pipelines if the sandbox repository does not already have it enabled.
2. Create `bitbucket-pipelines.yml` at the repo root using the configuration from section 12.
3. Commit and push to the test branch.
4. Open **Pipelines**, select the new run, and identify the stage, parallel, and step names in the UI.
5. Inspect the logs of **Check repository**, **Create shared metadata**, both parallel branches, and **Aggregate checks**.
6. Verify the artifacts `shared/commit.txt`, `results/a/status.txt`, and `results/b/status.txt`.
7. After the automatic portion passes, trigger **Manual final inspection** using an authorized account.
8. Record the start and end timestamps of each step and compare them against the expected execution order.

### 13.2. Observation Table

| Item | Expectation | Evidence |
| --- | --- | --- |
| Check repository | Runs first inside stage Prepare. | Start/end timestamps, logs. |
| Create shared metadata | Runs after Check repository. | Artifact file, step log. |
| Parallel A and B | Both belong to the parallel group; execution times may overlap. | Step timeline and logs. |
| Shared artifact | Read by both A and B. | `test -s shared/commit.txt` passes. |
| Separate artifacts | A produces `results/a`, B produces `results/b`. | Aggregate reads both files successfully. |
| Aggregate checks | Runs only after the parallel group passes validly. | Timestamp and PASS content. |
| Manual stage | Waits in a state requiring user activation. | Manual stage UI; user has Write access. |
| Two manual stage steps | Run sequentially after triggering the whole stage. | Individual timestamps/logs. |
| Deploy | **No real deployment**. | Logs print only sandbox messages. |

### 13.3. Controlled Failure Experiment

On **a separate test branch**, change the command in parallel step A to `exit 1` (or append `exit 1` after the test command):

- If the group has `fail-fast: true`, a still-running step B can be terminated when A fails; if B has already finished, there is nothing left to stop.
- Aggregate does not run along the default success path.
- The subsequent manual stage does not become ready as it would when all prior steps pass.
- The pipeline reports a failed status, and learners locate the failing step in the logs.

Next, test switching to `fail-fast: false` and observe that other steps still get a chance to finish, yet **the pipeline still fails** when a required step fails. Never set `on-fail: ignore` on security tests or release gates just to get a green pipeline.

### 13.4. Reflection Questions

1. When A and B start together, why cannot B immediately read `results/a/status.txt`?
2. Why do `results/a` and `results/b` need separate paths?
3. If `fail-fast` is enabled, how can logs from remaining tests be affected?
4. Why must a manual stage follow at least one automatic element?
5. Can `stage: Prepare inputs` be converted to `parallel` so its two child steps run concurrently if the second step needs an artifact from the first?

## 14. Applying This to a Node.js Project with PR Reviews

Suppose team `PAYMENTS` maintains repository `checkout-api` with `package-lock.json` and `lint`, `test`, and `build` scripts in `package.json`. A sensible design:

```yaml
image: node:22-bookworm

pipelines:
  pull-requests:
    "**":
      - step:
          name: Install and build
          script:
            - npm ci
            - npm run build
          artifacts:
            - dist/**

      - parallel:
          fail-fast: false
          steps:
            - step:
                name: Lint
                script:
                  - npm ci
                  - npm run lint
            - step:
                name: Unit tests
                script:
                  - npm ci
                  - npm test
            - step:
                name: Inspect built files
                script:
                  - test -d dist
                  - find dist -type f

      - stage:
          name: Post-test checks
          steps:
            - step:
                name: Verify manifest
                script:
                  - test -f package-lock.json
            - step:
                name: Summarize
                script:
                  - 'echo "PR checks completed for $BITBUCKET_COMMIT"'
```

**Prerequisites to run:** The `lint`, `test`, and `build` scripts must actually exist, `npm ci` requires a valid lockfile, and `npm run build` must output to `dist`. If the build outputs to `build/` or `target/`, adjust the artifact glob and checks accordingly. The team uses the Docker runtime on Bitbucket Cloud or a compatible Linux Docker runner.

The snippet sets `fail-fast: false` so reviewers see **all** lint and unit-test errors in a PR rather than stopping the remaining branch on the first error. Do not use `on-fail: ignore` to suppress errors. If SAST is needed, add a parallel step running a properly configured scanner; Code Insights reports help reviewers inspect findings, while CI build status and merge checks are needed to block merges when security policies fail.

**Separate CI from deployment:** never run production deployments automatically from an unreviewed PR source branch simply because the tests above passed. After merging into a protected branch, use a dedicated release pipeline or stage with environment permissions, manual gates where needed, and secret controls.

## 15. Common Issues and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| YAML rejects `parallel` inside `stage.steps` | **Parallel inside stage is not supported**. | Move `parallel` to the same level as `stage`. |
| YAML rejects `trigger: manual` on a child step | Stages cannot contain individual manual steps. | Place manual on the stage; ensure the stage is not first. |
| First pipeline element rejected for manual trigger | A manual step/stage cannot be the first element. | Place an automatic step before it or use a `custom` pipeline. |
| Parallel step B does not see file just created by A | Steps run independently and do not share artifacts across siblings in the same group. | Create the artifact before the group or use properly synchronized external storage. |
| Aggregate is missing some results | A branch failed, produced no artifact, or used the wrong glob. | Inspect step logs/artifacts and the `fail-fast` strategy. |
| Parallel reports overwrite each other | Two steps output files at the same path. | Use separate directories and aggregate sequentially afterward. |
| One failing test stops another branch | `fail-fast: true` or error policy. | Review config, separate tests with independent log value, and choose `fail-fast` intentionally. |
| Step fails but pipeline stays green | `on-fail: ignore` or a script masking exit codes with `|| true`. | Remove ignore from mandatory tests and propagate exit status properly. |
| Cannot use retry with `fail-fast` | `on-fail: retry/ignore` is incompatible within a parallel group using `fail-fast`. | Separate the jobs or choose a consistent failure strategy. |
| Parallel does not reduce duration | Runner queuing, repeated dependency installs, unsharded tests, or DB bottlenecks. | Measure startup/step times, use caching appropriately, and isolate test data. |
| Workspace hits parallelism limits | Exceeded plan concurrency quota or insufficient runners. | Reduce concurrent branches, check quotas and runner availability. |
| Deployment stage is locked/waiting | Another deployment is currently using the same environment. | Check the Deployments dashboard and in-progress runs; do not bypass with Admin tokens. |
| Cannot trigger manual stage | Prior step did not pass, missing Write/deployment permissions, or artifacts expired. | Check progress, permissions, artifact retention, and commit. |
| Rerun of a deployment step is rejected | A newer deployment exists for the environment or artifacts expired. | Follow the proper redeploy workflow and avoid stale outputs. |
| Step does not see variable from previous step | Each Docker step runs in its own container. | Use variables, `output-variables`, or artifacts for non-sensitive data. |
| Two pipelines run after one push | `default`/`branches` and `pull-requests` both match. | Review start conditions and CI goals to avoid unnecessary duplication. |
| Parallel step uses production deployment alongside test step | Deployment environment types in a parallel set must match. | Separate production deployment into an independent stage/step after tests. |
| Cannot override stage-level deployment in a child step | Stage-level attributes cannot be overridden by child steps. | Split into separate stages or adjust context at the stage level. |

### 15.1. Investigation Order

1. Identify the exact run, commit, branch/PR, and YAML being used.
2. Check **structure**: which level uses `step`, `stage`, or `parallel`; is there any disallowed nesting?
3. Inspect **status and timing** for each step, plus artifact uploads/downloads.
4. Verify required dependencies existed **before** parallel steps started.
5. Inspect `fail-fast`, `on-fail`, and actual exit codes.
6. Check runner capacity, image pulls, Git clone time, and cache usage.
7. If deployments are involved, check environment locks, permissions, and deployment history.
8. When fixing, test on a sandbox or test branch before updating release pipelines.

## 16. Pre-Production Design Checklist

- [ ] Each step has a single clear responsibility and readable log name.
- [ ] Steps depending on outputs are placed **after** the artifact-producing step.
- [ ] Stages contain only **sequential steps**; no nested `parallel` or individual manual steps.
- [ ] Parallel groups contain only **independent** steps that do not depend on files created by siblings.
- [ ] The first pipeline element does not use `trigger: manual`.
- [ ] `deployment`/`environment` attributes are placed on the stage, and child steps do not override shared properties.
- [ ] Artifacts are written to distinct paths per parallel step to avoid path collisions.
- [ ] Caches are not used as a replacement for artifact or state sharing.
- [ ] `fail-fast` is chosen intentionally based on fast-fail savings vs. collecting full logs.
- [ ] `on-fail: ignore` is never applied to mandatory unit tests, SAST, or deploy gates.
- [ ] Total step counts and concurrency fit within plan and runner limits.
- [ ] Deployment permissions, manual approvals, and secrets are isolated from untrusted PR builds.
- [ ] When a manual stage depends on artifacts, retention periods and rerun rules are accounted for.
- [ ] Branch and PR triggers are verified to prevent missing or duplicate pipeline runs.
- [ ] Tested on a sandbox repo, verifying step order, artifacts, status, and logs.

## 17. Self-Check Questions

**Q1.** Is a `stage` the same as a `parallel` group?  
**Answer:** No. `stage` groups **sequential** steps that can share attributes; `parallel` runs steps concurrently.

**Q2.** In Bitbucket Cloud, can `parallel` be placed inside `stage.steps`?  
**Answer:** No. Place `stage` and `parallel` at **the same pipeline level**.

**Q3.** Can two stages run in parallel by placing `stage` inside `parallel.steps`?  
**Answer:** No. Atlassian currently does not support **parallel stages**.

**Q4.** Does a stage with three steps run inside a single shared container?  
**Answer:** Not on the Docker runtime; each step still gets its own container and runs sequentially.

**Q5.** To manually approve an entire three-step staging group, where do you place `trigger: manual`?  
**Answer:** On the **stage**, not on the child steps.

**Q6.** Can a manual stage be the first element of the `default` pipeline?  
**Answer:** No. The first element must be automatic; to trigger an entire pipeline manually, use `custom`.

**Q7.** Parallel step A creates `results/a.txt`; can sibling step B in the same group automatically read that file?  
**Answer:** No. Only artifacts from steps before the group are available to the group; artifacts produced by siblings become available to steps **after** the group according to supported rules.

**Q8.** Two parallel steps both export `report.json`; which version is kept?  
**Answer:** There is an overwrite risk; Cloud rules specify that on a per-file collision, the step appearing **later in the YAML** wins. Avoid this by using separate directories.

**Q9.** Does `BITBUCKET_PARALLEL_STEP` start at 1 or 0?  
**Answer:** **0**. `BITBUCKET_PARALLEL_STEP_COUNT` is the total number of steps in the group.

**Q10.** Does `fail-fast: false` cause the pipeline to PASS even if one step fails?  
**Answer:** No. It only prevents forcibly terminating sibling steps; a mandatory step failure still fails the pipeline under default policy.

**Q11.** When should you use `fail-fast: true`?  
**Answer:** When one step's failure makes the results of other running steps less useful and you want to save time/resources; avoid it when you need full logs from all branches.

**Q12.** Can `on-fail: strategy: retry` be combined with `fail-fast: true` in the same parallel group?  
**Answer:** No, per documented restrictions: `retry/ignore` are incompatible with `fail-fast` on the same step or other steps in the parallel group.

**Q13.** Running three tests of 4, 6, and 5 minutes in parallel after a 2-minute prepare step gives what ideal elapsed time?  
**Answer:** **8 minutes** (2 + max(4,6,5)), compared to 17 minutes sequentially; total build minutes remain close to the sum of all step durations.

**Q14.** How does a deployment stage differ from a stage that only has a name?  
**Answer:** `deployment: staging` adds environment context, variables, permissions, locking, and tracking; a stage with only `name` does not perform a deployment.

**Q15.** Why shouldn't you arbitrarily redeploy an old stage after production has received a newer deployment?  
**Answer:** It could use stale artifacts/commits and overwrite newer state; Bitbucket enforces rerun conditions to reduce this risk.

**Q16.** A parallel PR pipeline runs lint and SAST; should `on-fail: ignore` be set on SAST to keep builds green?  
**Answer:** No, if SAST is a mandatory requirement. CI build status and merge checks must accurately reflect security policy.

**Q17.** What pattern allows collecting results from three parallel test steps?  
**Answer:** Each step exports artifacts under a distinct path, and a **sequential step after `parallel`** aggregates them.

**Q18.** Why might 10 parallel steps not be faster than 3 parallel steps?  
**Answer:** Repeated startup/cloning overhead, concurrency/runner limits, and resource contention; measure throughput and balance sharding.

**Q19.** Can you set `deployment: staging` on a stage and override it to `production` on a child step?  
**Answer:** No. Steps inside a stage cannot override attributes defined on the stage; split different environments into separate stages.

**Q20.** When a manual deployment stage's artifacts have expired, can you still click Run and use the old files?  
**Answer:** No. Verify artifact retention (typically 14 days), the commit, and deployment state; if expired, start a fresh pipeline run.

## 18. Key Takeaways

In **Bitbucket Cloud Pipelines**, a **step** is the unit of execution, a **stage** groups **sequential** steps with shared context/policies, and **parallel** runs **independent steps concurrently**. To build a **Prepare → parallel tests → Aggregate → manual staging** flow, place those blocks at the **same pipeline level** rather than nesting `parallel` inside `stage`. Pass outputs from earlier steps via artifacts, assign distinct paths per parallel branch, understand how `fail-fast` differs from `on-fail`, monitor concurrency, build minutes, and deployment locks, and protect secrets, branches, and PRs so advanced pipelines remain secure, auditable, and trustworthy for code reviews and merges.

### Official References

- [Atlassian — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/): parallel syntax, `fail-fast`, step limits, index/count variables, concurrency limits, and artifacts across parallel steps.
- [Atlassian — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/): sequential step groups, deployment/environment, manual stages, restrictions against nested parallel/conditional/manual steps, and reruns.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `step`, `script`, `after-script`, `on-fail`, `final` step, and error controls.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): placement of `pipelines`, `stage`, `parallel`, and YAML properties.
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): deployment environments, variables/permissions, environment locking, and test/staging/production ordering.
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): `default`, `branches`, `pull-requests`, and `custom` triggers.
- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/): sharing artifacts between steps, globs, and retention.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured variables and environment variables in parallel groups.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): protecting main branches and PR merge rights.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): using CI status in merge checks and plan-based enforcement.
