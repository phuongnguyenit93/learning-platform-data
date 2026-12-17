# Diagnosing Pipelines Failing to Trigger or Misconfigured YAML

A development team pushes a commit to Bitbucket yet sees no pipeline appear; or a pipeline appears yet immediately reports a configuration error on startup. These two phenomena may look alike, yet require different investigations. If no pipeline is created, check the push event, the configuration file on the exact updated branch, triggers, and service limits. If the pipeline was created yet cannot run steps, inspect YAML errors, images, runners, environment variables, and step logs.

Bitbucket Pipelines reads configuration from **`bitbucket-pipelines.yml` at the repository root**. The file must exist on the branch associated with the event and contain a pipeline definition matching the branch, pull request, tag, or trigger that occurred. A valid file on `main` does not automatically exist or take effect on other branches.

This lesson belongs to the **Troubleshooting** chapter of the **COLLABORATION_BITBUCKET** module. The module teaches collaborative development on Bitbucket across workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security. Content focuses on **Bitbucket Cloud Pipelines**. Bitbucket Data Center/Server uses an Integrated CI/CD model connecting Bamboo, Jenkins, or other CI servers; it does not use `bitbucket-pipelines.yml` to configure a built-in Pipelines service like Cloud.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish a pipeline that failed to trigger from one that triggered yet failed to run steps.
2. Confirm that Bitbucket Pipelines is enabled on the repository.
3. Verify the exact YAML file on the right branch and repository root.
4. Read `pipelines`, `default`, `branches`, `pull-requests`, `tags`, and `custom` structures.
5. Distinguish automatic pipelines, manual steps, custom pipelines, and scheduled pipelines.
6. Detect branch name case mismatches or non-matching patterns.
7. Check YAML indentation, tabs, lists, mappings, anchors, and configuration keys.
8. Understand conditions preventing a push from creating a build: `skip ci`, multiple refs, multiple commits, and oversized webhook payloads.
9. Diagnose pull request and tag pipelines.
10. Inspect advanced conditions using `triggers` and `condition`.
11. Separate trigger failures from unavailable runners or missing labels.
12. Use logs, the UI validator, manual runs, and sandboxes to isolate faults.
13. Troubleshoot sequentially with evidence rather than editing multiple YAML sections simultaneously.
14. Distinguish Bitbucket Cloud Pipelines from Data Center CI/CD integrations.

## 2. Distinguishing Three Incident States

| State | Symptom | Investigation path |
| --- | --- | --- |
| **No pipeline run** | Commit pushed yet no matching build appears on the Pipelines page. | Repository setting, YAML file on branch, trigger match, commit message, push event, and service limits. |
| **Run exists, invalid configuration** | Build appears then stops at parse/validate, typically with YAML or pipeline structure errors. | Error line, indentation, property names, schema, and branch config. |
| **Run exists, step waiting or failed** | Pipeline created yet step is pending, queued, or failed. | Runner labels/online state, image, script, permissions, secrets, service containers, and runtime logs. |

**Do not start by editing build scripts before knowing whether a pipeline was created.** If no run exists, the issue likely lies in triggers/file placement. If a run exists with red steps, the trigger worked and investigation should target execution.

## 3. Confirming the Right Product and Enabling Pipelines

### 3.1. Bitbucket Cloud

Bitbucket Pipelines is the integrated CI/CD service in Bitbucket Cloud. Before reading YAML, confirm:

1. The repository resides on `bitbucket.org` as Bitbucket Cloud.
2. The repository has appropriate Pipelines access.
3. Pipelines is enabled in **Repository settings → Pipelines → Settings**.
4. The repository contains a `bitbucket-pipelines.yml` configuration file.
5. The workspace/repository remains within build minutes, concurrency, and plan limits.

If Pipelines is disabled, even a valid YAML file will not trigger builds automatically.

### 3.2. Bitbucket Data Center/Server

Bitbucket Data Center is a Git server that integrates CI/CD with Bamboo or Jenkins via Integrated CI/CD and Application Links. External CI servers post build statuses back to Bitbucket via API. If using Data Center, check:

- The Application Link between Bitbucket and Bamboo/Jenkins.
- Integration plugins and CI server versions.
- Webhooks or CI server trigger plugins.
- Job/pipeline configuration in Bamboo/Jenkins.
- Repository read permissions for the CI service account.

`bitbucket-pipelines.yml` configures Bitbucket Cloud Pipelines. Do not look for an Enable Pipelines menu or apply Cloud trigger syntax to a Data Center instance.

## 4. Identifying the Exact Repository, Branch, and Commit

### 4.1. Confirm the Commit Reached Remote

Run read-only local commands:

```bash
git remote -v
git branch --show-current
git status -sb
git log -1 --oneline --decorate
git ls-remote --heads origin
```

Verify:

- Did the push succeed?
- Does the remote URL match the right workspace/repository?
- Does the commit SHA appear on Bitbucket?
- Which branch received the push?
- Were multiple branches/tags pushed simultaneously?

If the commit never reached remote, that is a Git/network/authentication error; Pipelines has not received a valid push event to process.

### 4.2. Confirm the YAML File on the Pushed Branch

In Bitbucket Cloud:

1. Open repository → **Source**.
2. Use the branch selector to pick the exact branch that received the commit.
3. Look for `bitbucket-pipelines.yml` in the root directory.
4. Open the file and confirm its contents at the latest commit.
5. Verify the exact filename, including hyphens and extension.

Having the file on `main` without having it on `feature/login` does not make `feature/login` pipelines run. Atlassian instructs checking the file on the exact branch receiving the push because configuration is read per branch.

### 4.3. Branch Names Are Case-Sensitive

Git branch names are case-sensitive. Branch names in YAML must also match exact casing:

| Actual branch | YAML pattern | Result |
| --- | --- | --- |
| `feature/login` | `feature/*` | Matches. |
| `Feature/login` | `feature/*` | Does not match due to casing. |
| `release/2.1` | `release/*` | Matches. |
| `Release/2.1` | `release/*` | Does not match due to casing. |

If YAML specifies key `main` while the actual branch is `Main`, the branch-specific pipeline will not trigger. Fix the YAML key or rename the branch per team convention; then re-check the file on that branch.

## 5. Understanding Pipeline Trigger Structure

Bitbucket Cloud uses selectors under the root `pipelines` key. Each selector serves a specific event type:

| Selector | When does it run? | Notes |
| --- | --- | --- |
| `default` | Commit pushed to a branch without a branch-specific definition. | Does not apply to tag pushes. |
| `branches` | Push/merge creates commits on a branch matching name or pattern. | Branch-specific pipeline replaces `default` for matching branches. |
| `pull-requests` | Pull request created/updated matching pattern. | Not equivalent to running on regular branch pushes. |
| `tags` | Tag push matching pattern. | Tag triggers have their own selector. |
| `custom` | Run manually or on a schedule. | Custom pipelines do not auto-run on branch pushes. |

### 5.1. Basic Configuration Example

The following example defines a default build, dedicated `main` pipeline, feature branch pipeline, PR pipeline, tag pipeline, and a custom pipeline:

```yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Build and test
        script:
          - echo "Build and test on unmatched branches"

  branches:
    main:
      - step:
          name: Build main
          script:
            - echo "Build main branch"
    "feature/*":
      - step:
          name: Test feature
          script:
            - echo "Test feature branch"

  pull-requests:
    "**":
      - step:
          name: Validate pull request
          script:
            - echo "Validate PR"

  tags:
    "v*":
      - step:
          name: Release tag
          script:
            - echo "Build release tag"

  custom:
    manual-smoke-test:
      - step:
          name: Manual smoke test
          script:
            - echo "Run smoke test"
```

This configuration illustrates selectors. In real repositories, replace images, scripts, and branch patterns per project; never put secrets in YAML files.

### 5.2. `default` Does Not Always Run

`default` runs on branches lacking a dedicated definition in `branches`. For instance, given:

```yaml
pipelines:
  default:
    - step:
        script:
          - echo "Default"
  branches:
    main:
      - step:
          script:
            - echo "Main only"
```

Pushing to `main` runs `main`'s dedicated config, not both definitions cumulatively. Pushing to `feature/demo`—which matches no branch-specific key—uses `default`.

### 5.3. Branch-Specific Pipelines Replace `default`

A common misconception is assuming `default` runs first followed by `branches`. In reality, when a branch has a dedicated definition, only that branch pipeline is chosen for the branch. If both shared build steps and dedicated steps are needed, declare all needed steps inside the branch-specific pipeline or reuse them via YAML anchors/definitions.

### 5.4. Pull Request Pipelines

`branches` reacts to commits pushed to branches; `pull-requests` reacts to PR events. If a team wants checks to run when PRs are opened or updated, declare the appropriate `pull-requests` selector. Do not declare only `branches: main` and expect a PR pipeline to run from that selector prior to merging.

### 5.5. Tags Pipelines

Tags are distinct Git refs. If a release workflow is declared only under `branches`, pushing tag `v1.2.0` will not automatically invoke that workflow. Use `tags` with an appropriate pattern and confirm the tag was pushed to remote.

## 6. Custom, Manual, and Scheduled Pipelines

### 6.1. Custom Pipelines Run Only When Invoked

Pipelines placed under `custom` never run automatically when commits are pushed to branches. They are designed for on-demand tasks such as smoke tests, approved deployments, or release creation:

```yaml
pipelines:
  custom:
    deploy-staging:
      - step:
          name: Deploy staging
          script:
            - ./deploy-staging.sh
```

If only `custom` exists and the team waits for builds to auto-run after a push, zero pipeline runs will appear. Open the Pipelines page and click Run pipeline, or attach a schedule if periodic runs are intended.

### 6.2. Manual Steps Differ from Custom Pipelines

`trigger: manual` marks a single step within an already-triggered pipeline. The pipeline still requires an automatic first step; the very first step cannot be manual. Example:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Build
          script:
            - ./build.sh
      - step:
          name: Deploy production
          trigger: manual
          script:
            - ./deploy-production.sh
```

Here, pushing to `main` creates the pipeline and runs Build; Deploy production waits for a user to click Run. If the entire pipeline should run solely on demand, place it under `custom`.

### 6.3. Scheduled Pipelines

Schedules run pipelines hourly/daily/weekly. The scheduled pipeline must exist in the YAML file of the selected branch; scheduled runs use that branch's HEAD commit. If the scheduled branch lacks a custom pipeline of that name, the schedule has no valid configuration to invoke.

When investigating a scheduled pipeline that failed to run, check:

- Does the schedule still exist and remain enabled?
- Are the exact branch and custom pipeline selected?
- Does the YAML on that branch define the matching pipeline name?
- Are display timezone and UTC scheduling understood accurately?

## 7. Advanced Conditions with `triggers` and `condition`

Bitbucket Cloud also supports a root `triggers` key to evaluate logical conditions invoking one or more custom pipelines from an event. This is an advanced syntax, distinct from traditional `branches` or `pull-requests` selectors.

Example:

```yaml
pipelines:
  custom:
    pr-main-validation:
      - step:
          name: Validate PR to main
          script:
            - echo "Validate PR source branch"

triggers:
  pullrequest-push:
    - condition: BITBUCKET_PR_DESTINATION_BRANCH == "main"
      pipelines:
        - pr-main-validation
```

Key points to remember:

- `triggers` is a root YAML property.
- Only pipelines defined under `custom` can be referenced in `triggers`.
- Names listed in `pipelines` must match custom pipeline keys exactly.
- Conditions use variables like `BITBUCKET_BRANCH`, `BITBUCKET_TAG`, `BITBUCKET_PR_DESTINATION_BRANCH`, and non-secured workspace/repository variables.
- Variable names and string literals are case-sensitive; variables must be spelled accurately and strings quoted.
- Syntax errors or wrong variable names in conditions cause logic not to match.

When using this newer trigger syntax, check the event selector, variables permitted for that event, and condition evaluation against current documentation. Do not confuse `triggers` with `pipelines: custom`: one describes the event/condition, while the other defines the pipeline to invoke.

## 8. Checking YAML Syntax or Structural Errors

### 8.1. YAML Uses Spaces, Never Tabs

YAML requires consistent space indentation. Tab indentation causes parser errors such as `found character that cannot start any token` or parse errors on script lines. Using 2 spaces per level is a clean convention:

```yaml
pipelines:
  default:
    - step:
        name: Test
        script:
          - echo "hello"
```

Never mix tabs and spaces. If an editor inserts tabs automatically, switch indentation settings to spaces and replace leading tabs with spaces.

### 8.2. Verify Exact Nesting Levels

These structures must sit at exact nesting depths:

- `pipelines` is a root key.
- `default`, `branches`, `pull-requests`, `tags`, and `custom` sit beneath `pipelines`.
- Branch/tag/pipeline names sit beneath their corresponding selectors.
- `step` items sit in the pipeline list.
- `script` is a command list inside a step.

Incorrect example placing `default` at the same level as `pipelines`:

```yaml
pipelines:
default:
  - step:
      script:
        - echo "wrong indentation"
```

Correct example:

```yaml
pipelines:
  default:
    - step:
        script:
          - echo "correct indentation"
```

### 8.3. `script` Must Be a Command List

Declare `script` as a YAML sequence:

```yaml
script:
  - npm ci
  - npm test
  - npm run build
```

Do not write a raw multi-line scalar string instead of a command list. If scripts grow complex, place them in shell scripts inside the repository and invoke the file from the pipeline. That simplifies local testing, reviews, and avoids quoting/indentation bugs.

### 8.4. Quote Values Containing Special Characters

YAML gives special meaning to characters like colons, hashes, ampersands, asterisks, braces, and brackets. When commands or branch names contain characters parsers may misinterpret, wrap strings in appropriate quotes:

```yaml
pipelines:
  branches:
    "feature/*":
      - step:
          script:
            - 'echo "Build feature branch"'
            - 'echo "Result: success"'
```

If a command mixes multiple quote types, colons, or long shell expressions, move the command into a script file rather than stuffing it into YAML.

### 8.5. Inspecting YAML Anchors and Aliases

YAML anchors (`&name`) and aliases (`*name`) reuse configuration blocks:

```yaml
definitions:
  steps:
    - step: &build-test
        name: Build and test
        script:
          - npm ci
          - npm test

pipelines:
  branches:
    develop:
      - step: *build-test
    main:
      - step: *build-test
```

Common mistakes:

- Anchor not defined before the alias references it.
- Misspelled alias name.
- Wrong indentation inside the anchored block.
- Invalid characters in anchor/alias names.
- Malformed YAML merge key overrides.

If YAML breaks after adding anchors, temporarily replace aliases with full inline steps to see whether the issue lies in anchors or elsewhere. Once working, reintroduce anchors incrementally.

### 8.6. Avoiding Duplicate Definitions and Misplaced Keys

Check:

- Only one `pipelines` mapping exists at root.
- `branches` is not nested inside `default` or inside a `step`.
- `triggers`, if used, sits at root alongside `pipelines`.
- `definitions` sits at root, not nested inside a branch.
- `image`, `options`, `clone`, `definitions`, and `pipelines` sit at positions matching the configuration reference.
- Pipeline names invoked in `triggers` exist under `custom`.

A generic YAML parser may read a file cleanly while the structure remains invalid under the Bitbucket Pipelines schema. Therefore, generic YAML syntax checks do not replace Bitbucket's validator.

### 8.7. How to Debug YAML Errors

1. Open the repository's Pipelines/Run page and read the validation message.
2. Note the line and column cited in the error.
3. Open the exact YAML version on the failing branch.
4. Check indentation above and below the reported line.
5. Verify properties sit under the right parent and have the right data types.
6. Temporarily trim the file down to a minimal one-step pipeline.
7. Re-add sections incrementally to isolate the offending block.

Generic YAML linters catch syntax errors yet miss Bitbucket-specific schemas. Run configurations through the Bitbucket validator/editor after linting to confirm supported keys and structures.

## 9. Reasons a Push Does Not Create a Pipeline

Atlassian lists specific reasons why a pushed commit produces no build:

### 9.1. Branch Lacks a Matching Definition

Check the YAML file on the branch and whether selectors match the branch name. A minor typo or casing mismatch prevents matching.

To build every branch, use `default`. To build only a subset of branches, add explicit patterns under `branches`.

### 9.2. Pushing More Than Five Refs

Bitbucket Cloud does not trigger pipelines for a single push containing **more than 5 refs** (branches, tags, or bookmarks). If a push updates many refs at once, split it into smaller batches of at most 5 refs per push.

Inspect push output and the list of refs actually transmitted; do not count commits alone. Pushing multiple branches/tags can exceed the limit even when each branch adds only one commit.

### 9.3. Pushing Multiple Commits in One Push

When one push contains multiple commits on the same branch, Pipelines by default triggers a build only for the **HEAD commit of that push**. Separate builds are not created for intermediate commits.

To verify an older commit, select that commit on the Commits page and click Run pipeline for it. If workflows require a build per commit, push commits individually per team policy.

### 9.4. Commit Message Contains `[skip ci]` or `[ci skip]`

Bitbucket Cloud recognizes both tags to skip automatic pipelines:

```text
Update generated API client [skip ci]
```

Per Atlassian KB, the tag must appear within the **first 200 characters** of the commit message. Variants like `[skip-ci]` are not equivalent. Skip CI suppresses only automatic triggers; users can still run pipelines manually.

Before removing tags or creating new commits, check why the committer skipped the build. Never strip skip tags indiscriminately; teams often intentionally skip CI on automated generation commits.

### 9.5. Webhook Payload Exceeds 256 KB

Automatic pipeline builds are triggered by push webhooks. Webhook payloads have a **256 KB** limit. Exceeding that limit can prevent webhooks and pipelines from triggering.

Atlassian notes causes such as unusually large commit messages or oversized PR descriptions for pull-request builds. Customers currently have no direct way to inspect exact payload sizes; Atlassian Support can verify them.

If payload size is suspected:

- Check commit messages and PR descriptions for abnormally huge text.
- Trim unnecessary content per team commit/PR standards.
- Test a smaller push in a sandbox.
- If still suspected, open an Atlassian Support ticket with repository, commit, and event timestamp.

## 10. Checking Triggers by Event Type

| Event | Required configuration | Common reasons for not running |
| --- | --- | --- |
| Branch push | `default` or `branches` matches branch. | YAML missing on branch, pattern/case mismatch, skip CI. |
| Pull request create/update | `pull-requests` matches source branch or matching `triggers` event. | Only branch pipeline declared; wrong PR selector/condition. |
| Tag push | `tags` matches tag name. | Only `branches` declared; wrong tag pattern. |
| Manual run | Pipeline under `custom` or manually runnable definition. | Pipeline not declared; user lacks Write permission. |
| Scheduled run | Schedule invokes right custom pipeline on branch with YAML. | Schedule targets wrong branch or pipeline name missing. |
| Event condition-based | Valid root `triggers`, event type, condition, and custom pipeline. | Wrong event, wrong variable, or condition evaluates false. |

### 10.1. Pull Request Does Not Trigger Pipeline

Check:

1. Was the PR created or updated on the right repository?
2. Does the YAML file exist on the branch Bitbucket evaluates for PR configuration?
3. Is a `pull-requests` selector present?
4. Does the pattern match the source branch?
5. If using `triggers`, are the event type and condition accurate?
6. Is the PR description oversized, pushing the webhook payload past the limit?

Do not use `branches` as sole proof that PR events are configured.

### 10.2. Tag Push Does Not Trigger Pipeline

Confirm the tag was pushed:

```bash
git tag --list
git ls-remote --tags origin
git push origin v1.2.0
```

Then confirm the `tags` selector and pattern. A `branches` selector does not substitute for `tags`.

### 10.3. Custom Pipeline Does Not Auto-Run

If configuration contains only:

```yaml
pipelines:
  custom:
    security-scan:
      - step:
          script:
            - ./scan.sh
```

pushing commits will not create automatic runs for `security-scan`. Users with Write permission can click Run pipeline from the UI; schedules can also invoke custom pipelines.

## 11. Pipeline Created Yet Step Does Not Run

Once a pipeline run exists, shift focus to runners and runtime:

### 11.1. Self-Hosted Runner Unavailable

If a step declares `runs-on`, Bitbucket looks for an online runner carrying every requested label. Check:

- Is the runner installed and registered at the right workspace/repository?
- Is the runner Online or Offline?
- Do all labels in YAML match labels on the runner?
- Is the runner compatible with the step type, e.g., `linux.shell`, `linux`, `windows`, or `macos`?
- Are runners busy and is the step queued?

If no online runner matches all labels, the step can fail. If all matching runners are busy, the step waits in the queue until one frees up.

### 11.2. Wrong Runner Type or Label

Example:

```yaml
pipelines:
  default:
    - step:
        name: Run on Linux shell runner
        runs-on:
          - self.hosted
          - linux.shell
        script:
          - ./ci/test.sh
```

If the `linux.shell` label is omitted, the scheduler may interpret the step as a Linux Docker step. `runs-on` must reflect the exact runner type and actual labels.

### 11.3. Distinguishing Queued from Not Triggered

| State | Meaning | Action |
| --- | --- | --- |
| No run | Trigger never created a pipeline. | Return to checking file, selectors, push events, and limits. |
| Run waiting for runner | Pipeline created; matching runner busy or absent. | Check runner online state/labels/capacity. |
| Step failed before script | Image, runtime, service, or step config error. | Inspect step initialization and image logs. |
| Step failed inside script | Command exited non-zero or dependency/script failed. | Inspect commands and step logs. |

## 12. Ordered Diagnostic Procedure

1. **Confirm product:** Cloud Pipelines or Data Center CI integration?
2. **Confirm event:** did commit push succeed, PR update, or tag push?
3. **Confirm status:** does a pipeline run exist, or is there zero run?
4. **Confirm setting:** is Pipelines enabled on the repository?
5. **Confirm file:** does `bitbucket-pipelines.yml` exist at root on the relevant branch/commit?
6. **Confirm selector:** does default/branch/PR/tag/custom match the event?
7. **Confirm commit:** is `[skip ci]` or `[ci skip]` within the first 200 characters?
8. **Confirm push limits:** were more than 5 refs or multiple commits pushed in one batch?
9. **Confirm webhook:** are there signs payload exceeded 256 KB?
10. **Confirm YAML:** are tabs, indentation, lists, mappings, anchors, and properties valid?
11. **If run exists:** check runners, labels, images, secrets, and scripts.
12. **Test manually:** run the pipeline on the specific branch/commit to separate trigger errors from execution errors.

### 12.1. Decision Flow Diagram

```mermaid
flowchart TD
    A["Push / PR / tag event"] --> B{"Pipeline run exists?"}
    B -- "No" --> C["Check Pipelines enabled"]
    C --> D["Check YAML at branch root"]
    D --> E["Check selector, casing, and pattern"]
    E --> F["Check skip-ci, refs, webhook"]
    F --> G["Try manual Run pipeline"]
    B -- "Yes" --> H{"Configuration valid?"}
    H -- "No" --> I["Fix YAML per error line"]
    H -- "Yes" --> J{"Step assigned a runner?"}
    J -- "No" --> K["Check runner online state and labels"]
    J -- "Yes" --> L["Read image, script, and runtime logs"]
```

## 13. Symptom and Resolution Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No build after push. | Pipelines disabled, YAML missing on branch, selector mismatch. | Enable Pipelines, verify file on pushed branch and selectors. |
| YAML exists on `main` yet feature branch skips. | File missing on feature branch or branch lacks matching trigger. | Add file/config to target branch and push commit. |
| Branch pipeline skips despite right-looking name. | Case mismatch or wildcard fails to match. | Compare exact branch name against YAML key. |
| Only `main` builds; other branches never build. | Only `main` declared; `default` missing or file absent elsewhere. | Add `default` or intended branch patterns. |
| PR lacks build while branch push builds. | Missing `pull-requests` selector or PR trigger condition. | Declare PR pipeline or matching event trigger. |
| Release tag fails to run. | Workflow declares only `branches` selector. | Add `tags` selector and verify remote tag. |
| Custom pipeline does not run after push. | Custom runs only manually/scheduled. | Run pipeline from UI or add automatic selector if intended. |
| Pipeline skips one specific commit. | Commit message contains skip-ci tag. | Check first 200 characters; remove tag only if build is genuinely required. |
| Pushing many branches/tags produces no build. | Push exceeded 5 refs. | Split push into smaller batches. |
| Pushing multiple commits creates one build. | Only push HEAD triggers automatically. | Run manually on older commits or push one commit at a time if required. |
| PR/push event lacks webhook run. | Webhook payload may exceed 256 KB. | Verify commit/PR payload size with Atlassian Support; trim oversized content. |
| Build appears yet YAML invalid. | Tabs, indentation, structure, or property errors. | Fix line flagged by validator, re-verify schema. |
| Step stays queued. | Matching runners are busy. | Check runner pool, concurrency, and labels. |
| Step fails finding no runner. | Runner offline or missing required labels. | Bring runner online or align `runs-on` labels. |
| Pipeline runs yet script misses command. | Image lacks runtime/tool or dependency uninstalled. | Select proper image and install dependencies before calling commands. |
| Scheduled pipeline skips. | Schedule points to wrong branch or custom pipeline missing from branch YAML. | Fix schedule and verify pipeline key exists on branch. |
| Pipelines missing in Data Center. | Looking for Cloud Pipelines inside self-managed product. | Check Bamboo/Jenkins integration, webhooks, and CI jobs. |
| Error "running a lot of pipelines at the same time". | Multi-ref push or too many concurrent steps in workspace. | Split pushed refs, lower parallelism, check other workspace repositories. |

## 14. Using Manual Runs to Isolate Faults

Manual runs verify whether a pipeline definition is valid and steps can execute. They do not prove automatic triggers are configured accurately.

### 14.1. Run Pipeline for a Branch

1. Open repository → **Pipelines**.
2. Click **Run pipeline**.
3. Select the target branch.
4. Select the matching pipeline definition.
5. Provide permitted custom variables if needed.
6. Run and inspect logs.

Pipelines can also be launched from the Branches page Actions menu or the Commits page for a specific commit.

### 14.2. Interpreting Manual Run Results

| Result | Conclusion to draw |
| --- | --- |
| Manual run succeeds, automatic fails to trigger. | Definition is executable; focus investigation on triggers, branch files, events, and push limits. |
| Manual run also reports YAML invalid. | Fault lies in configuration or schema. |
| Manual run creates run yet step queues. | Check runner/capacity. |
| Manual run executes yet script fails. | Triggers are not causing the script error; read runtime logs. |
| Pipeline definition missing from manual list. | Check file on branch, custom pipeline key, and operator permissions. |

### 14.3. Do Not Use Manual Runs to Mask Broken Automatic Triggers

If the team has to trigger builds manually on every push, the pipeline is not fulfilling CI goals. After a manual run succeeds, revisit selectors and push a small test commit to verify automatic triggers work.

## 15. Comprehensive Hands-On Lab

### 15.1. Sandbox Context

Create a test repository with branches:

- `main`
- `develop`
- `feature/login`
- `Feature/payment`
- `release/1.0`

Goals:

- Automatic builds for branches without dedicated rules.
- Dedicated builds for `main` and feature branches.
- Validation runs when PRs open/update.
- Release pipeline runs when tags matching `v*` are pushed.
- Manual-only custom smoke test.

### 15.2. Sample Configuration

```yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Default checks
        script:
          - echo "Default branch checks"

  branches:
    main:
      - step:
          name: Main build
          script:
            - echo "Build main"
    develop:
      - step:
          name: Integration build
          script:
            - echo "Build develop"
    "feature/*":
      - step:
          name: Feature tests
          script:
            - echo "Test feature"

  pull-requests:
    "**":
      - step:
          name: PR validation
          script:
            - echo "Validate pull request"

  tags:
    "v*":
      - step:
          name: Release check
          script:
            - echo "Validate release tag"

  custom:
    smoke:
      - step:
          name: Manual smoke test
          script:
            - echo "Smoke test"
```

Note: branch `Feature/payment` differs in casing from pattern `feature/*`, so it does not match that pattern. If that branch needs its own pipeline, adjust the pattern or branch naming convention.

### 15.3. Test Trigger Cases

1. Push a commit to `develop`.
2. Push a commit to `feature/login`.
3. Push a commit to `Feature/payment`.
4. Open a PR from a feature branch to `main`.
5. Push tag `v1.0.0`.
6. Push a branch matching no dedicated rule to verify `default`.
7. Run custom `smoke` via Run pipeline.
8. Test a commit with `[skip ci]` in the first 200 characters.

### 15.4. Test YAML Errors

On a test branch, introduce each error one at a time:

- Replace one indentation with a tab.
- Place `default` at the same level as `pipelines`.
- Change `script` from a list to a scalar.
- Misspell `pull-requests`.
- Change a branch key to a non-matching name.
- Add an alias referencing a non-existent anchor.

Introduce one error per iteration. Use the validator/logs to locate the failing line, fix, commit, and rerun. Never commit intentionally broken configs to the main branch.

### 15.5. Test Matrix

| ID | Test | Expected result |
| --- | --- | --- |
| P01 | Push to branch without dedicated rule. | Default pipeline runs. |
| P02 | Push to `main`. | Main pipeline runs; default does not also run. |
| P03 | Push to `feature/login`. | Feature pipeline runs. |
| P04 | Push to `Feature/payment`. | Does not match `feature/*` due to casing; falls back to default if no other rule matches. |
| P05 | Open/update PR. | PR validation runs. |
| P06 | Push tag `v1.0.0`. | Tag pipeline runs. |
| P07 | Push commit with skip-ci tag. | Automatic pipeline skipped. |
| P08 | Run custom `smoke` from UI. | Pipeline runs on demand. |
| P09 | Custom `smoke` exists only in YAML. | Does not auto-run on push. |
| P10 | YAML has tab indentation. | Validator reports parse/indent error. |
| P11 | Step requires non-existent runner label. | Step finds no matching runner or fails. |
| P12 | Push more than 5 refs simultaneously. | No automatic pipeline triggers for that push. |

### 15.6. Passing Criteria

Learners pass when they:

- Identify the exact branch/YAML file evaluated for the event.
- Explain why each selector matches or misses.
- Fix at least one YAML syntax error and one branch pattern error.
- Distinguish a passing manual run from a working automatic trigger.
- Classify trigger, validation, and runner/runtime failures.
- Record before/after evidence without breaking production branches for testing.

## 16. Troubleshooting Checklist

**Product and Settings**

- [ ] Confirmed Cloud Pipelines vs. Data Center CI integration.
- [ ] Cloud repository has Pipelines enabled.
- [ ] Checked workspace/repository build minutes and concurrency.

**Branch and Config File**

- [ ] Confirmed push/PR/tag event reached remote.
- [ ] Opened the exact branch in Source.
- [ ] `bitbucket-pipelines.yml` sits at that branch's root.
- [ ] Filename and extension are exact.
- [ ] Branch keys/patterns match exact casing.
- [ ] Checked `default`, `branches`, `pull-requests`, `tags`, `custom`, and `triggers`.

**Triggers and Limits**

- [ ] No `[skip ci]` or `[ci skip]` within first 200 characters if automatic build expected.
- [ ] Push did not exceed 5 refs.
- [ ] Understood multi-commit pushes trigger only HEAD.
- [ ] Considered the 256 KB webhook payload limit when pushes/PRs produce no run.
- [ ] Custom pipelines invoked manually or scheduled properly.

**YAML and Runtime**

- [ ] Zero tab indentation.
- [ ] `pipelines` and selectors at exact nesting depths.
- [ ] `script` is a command list.
- [ ] Anchors/aliases and branch patterns valid.
- [ ] Bitbucket validator reports zero schema errors.
- [ ] If run exists, runner is online and labels match.
- [ ] Images, scripts, secrets, and dependencies inspected.

**Results**

- [ ] Manual run used to isolate errors, not substitute for automatic triggers.
- [ ] Pushed a test commit confirming actual triggers.
- [ ] Saved logs, commit SHA, branch, and before/after evidence.
- [ ] YAML changes reviewed and tested on sandbox before merging.

## 17. Self-Check Questions

**Question 1.** What is the Bitbucket Cloud Pipelines config file named and where must it reside?  
**Answer:** `bitbucket-pipelines.yml` at the repository root, present on the branch tied to the event.

**Question 2.** If the YAML file exists on `main`, can every branch automatically use it?  
**Answer:** No. Check the file on the specific branch receiving the push/used for the pipeline event.

**Question 3.** When does `default` run?  
**Answer:** When pushing to a branch lacking a branch-specific pipeline definition; does not apply to tag pushes.

**Question 4.** If a branch has its own definition under `branches`, does `default` also run?  
**Answer:** No. The branch-specific definition is chosen for matching branches.

**Question 5.** Which selector runs pipelines when PRs are created/updated?  
**Answer:** `pull-requests`, or a matching event config inside `triggers`.

**Question 6.** Do pipelines under `custom` run automatically on push?  
**Answer:** No. They are invoked manually or via schedule.

**Question 7.** Can a manual step be the very first step of a pipeline?  
**Answer:** No. A pipeline requires an automatic first step; manual steps appear in later steps.

**Question 8.** Are branch names case-sensitive?  
**Answer:** Yes. Branch names and YAML patterns must match exact casing.

**Question 9.** Should YAML indentation use tabs or spaces?  
**Answer:** Use spaces, never tab indentation.

**Question 10.** Which data type should `script` use?  
**Answer:** A command list (sequence), where each command is an item.

**Question 11.** Where does `triggers` sit in YAML?  
**Answer:** At root, at the same level as `pipelines`; invoked pipelines must be defined under `custom`.

**Question 12.** Does pushing more than 5 refs trigger pipelines?  
**Answer:** Bitbucket Cloud does not run pipelines for pushes containing more than 5 refs such as branches/tags/bookmarks.

**Question 13.** Pushing 4 commits at once creates how many automatic branch builds?  
**Answer:** By default, triggers a build only for the HEAD commit of that push.

**Question 14.** Which two labels skip automatic pipelines?  
**Answer:** `[skip ci]` and `[ci skip]`, within the first 200 characters of the commit message.

**Question 15.** What is the webhook payload limit tied to pipeline triggers?  
**Answer:** 256 KB; larger payloads can prevent webhooks and pipelines from triggering.

**Question 16.** If a manual run succeeds while automatic builds fail to trigger, what should be investigated?  
**Answer:** YAML file on the branch, selectors, branch case/patterns, skip-ci, pushed refs, and webhook events.

**Question 17.** If a pipeline was created yet steps remain queued, what should be checked?  
**Answer:** Whether self-hosted runners are online, match all labels, and whether runners are busy.

**Question 18.** What issue can omitting the `linux.shell` label cause?  
**Answer:** The scheduler may treat the step as a Linux Docker step rather than a Linux Shell runner.

**Question 19.** Does Bitbucket Data Center use Bitbucket Cloud Pipelines YAML?  
**Answer:** No. Data Center integrates CI/CD with Bamboo, Jenkins, or external CI servers.

**Question 20.** What is the minimum evidence proving an issue is resolved?  
**Answer:** Exact commit SHA and branch, pipeline run created automatically for the expected event, valid configuration, and steps running/passing as intended.

## 18. Key Takeaways

When a pipeline fails to trigger, first verify the product, event, and run state. Bitbucket Cloud reads `bitbucket-pipelines.yml` from the root of the relevant branch; `default`, `branches`, `pull-requests`, `tags`, `custom`, and `triggers` selectors dictate which pipeline runs. Branch names are case-sensitive. Custom pipelines do not auto-run on push. YAML must use spaces, exact nesting depths, and valid schemas. Specific causes preventing builds from appearing include `[skip ci]`/`[ci skip]` in the first 200 characters, pushing over 5 refs, multi-commit pushes (triggering only HEAD), and webhook payloads exceeding 256 KB. If a pipeline exists yet steps wait or fail, inspect runners, labels, images, and runtime logs. Bitbucket Data Center uses Integrated CI/CD with Bamboo/Jenkins or external CI servers; do not apply Cloud Pipelines configs to Data Center.

### Official References

- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/): Cloud Pipelines service and config file placement.
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): `default`, `branches`, `pull-requests`, `tags`, `triggers`, and conditions.
- [Atlassian — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): `custom`, manual steps, and schedules.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML structure and properties.
- [Atlassian — Bitbucket Pipelines build was not triggered for a particular commit](https://support.atlassian.com/bitbucket-cloud/kb/the-build-was-not-triggered-for-a-particular-commit/): branch file, push refs, multiple commits, skip CI, and webhook payloads.
- [Atlassian — Bitbucket Pipelines not triggering builds for specific branches](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipelines-not-triggering-builds-for-specific-branches/): case-sensitive branch names.
- [Atlassian — Bitbucket Cloud Pipeline error about found character that cannot start any token](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pipeline-error-about-found-character-that-cannot-start-any-token/): YAML tab indentation error.
- [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): runner labels, online status, and runner types.
- [Atlassian — Limitations of Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/): push ref limits, build minutes, and concurrency.
- [Atlassian — Integrate your CI/CD pipeline, Bitbucket Data Center 10.3](https://confluence.atlassian.com/bitbucketserver103/integrate-your-ci-cd-pipeline-1822722435.html): Integrated CI/CD with Bamboo and Jenkins on Data Center.
