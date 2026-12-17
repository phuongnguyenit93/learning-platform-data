# Enabling Pipelines and Creating Your First bitbucket-pipelines.yml

## Lesson Objectives

In the **Pipelines Basics** chapter of the **COLLABORATION_BITBUCKET** module, the team already has a workspace, Git repository, branches, and pull requests for collaborating on source code. The next step is establishing **CI (Continuous Integration)**: automatically validating newly pushed changes instead of relying solely on tests run on a developer's local machine. **Bitbucket Pipelines** is the integrated CI/CD service in Bitbucket Cloud; it can run builds, tests, packaging, and release steps based on a YAML configuration file inside the repository.

This lesson focuses on **enabling Pipelines and creating a first pipeline that runs successfully**. You do not yet need to configure deployments, custom runners, webhooks, or cloud credentials. Upon completion, you will be able to:

1. Explain pipelines, steps, build images, triggers, build logs, and the relationship between commits, branches, and PRs.
2. Verify permissions, quotas, and enable Pipelines for the right repository in the workspace.
3. Create the `bitbucket-pipelines.yml` file at the **repository root**, using either the web editor or local Git.
4. Understand the minimal YAML structure with `image`, `pipelines.default`, `step`, and `script`.
5. Run or trigger the first pipeline, read its status and logs to confirm success.
6. Distinguish `default`, `branches`, `pull-requests`, `tags`, and `custom` at a basic level.
7. Troubleshoot common errors and follow security principles when introducing CI configuration to a team.

> **Scope:** Instructions are for **Bitbucket Cloud** at https://bitbucket.org, not Bitbucket Data Center. The workspace name `team-platform`, repository `ci-sandbox`, and branch `feature/first-pipeline` are examples only. Practice on a sandbox repository permitted to use Pipelines; do not modify build or release configurations of production repositories without owner approval.

## 1. What Does Pipelines Do in the Collaboration Workflow?

### 1.1. From Commit to Automated Build

A pipeline is a sequence of jobs executed per configuration. For example, when a developer pushes a commit:

1. Bitbucket receives the commit on the branch.
2. If Pipelines is enabled and the commit's YAML contains a definition matching the event, a **pipeline run** is created.
3. Pipelines prepares an execution environment, typically a **Docker container** on cloud infrastructure provided by Atlassian.
4. Commands in `script` execute in order and generate **logs**.
5. When all required steps succeed, the pipeline is marked **Successful**; if a command or step errors, you may see **Failed** or **Error**.
6. Authors and reviewers can view the build status when evaluating a pull request. If the repository has appropriate merge checks configured, the build status is one factor determining mergeability.

~~~mermaid
flowchart LR
    A["Developer edits code<br/>on feature branch"] --> B["git commit / git push"]
    B --> C["Bitbucket Cloud"]
    C --> D["Read bitbucket-pipelines.yml<br/>of the target revision"]
    D --> E["Create step / container"]
    E --> F["Run script: build / test"]
    F --> G{"Commands succeeded?"}
    G -->|Yes| H["Successful<br/>display build status"]
    G -->|No| I["Failed / Error<br/>open log to find cause"]
    H --> J["Pull request / review<br/>merge checks if configured"]
    I --> K["Fix code or YAML<br/>push new commit"]
    K --> C
~~~

A pipeline **is not a pull request** and **does not automatically approve code**. Passing tests only proves that the checks configured in YAML passed. Design review, security review, branch write permissions, merge checks, and release workflows remain the team's responsibility.

### 1.2. First Concepts

| Term | Meaning | Example in This Lesson |
| --- | --- | --- |
| **CI** | Continuous Integration, running checks when code changes | Ensuring README or basic tests are valid |
| **CD** | Continuous Delivery/Deployment, if designed | Not used in the first lesson |
| **Pipeline** | Workflow consisting of one or more steps | `pipelines.default` |
| **Step** | An execution unit with a name and script commands | `step.name: Verify README` |
| **Image** | Docker image serving as the command runtime environment | `alpine:3.22` |
| **Script** | Ordered list of shell commands | `echo` and `test` |
| **Trigger** | Condition starting the pipeline | Push to a branch without a specific rule |
| **Run / build** | A specific pipeline execution | Run linked to a commit hash |
| **Build log** | Output and errors from commands inside a step | README verification result |
| **Runner** | Agent executing steps; can be cloud or self-managed | This lesson uses the default cloud environment |

### 1.3. How Pipelines Differs from Webhooks and Runners

Bitbucket has several easily confused concepts:

- **Bitbucket Pipelines:** service orchestrating CI/CD jobs using `bitbucket-pipelines.yml`.
- **Webhook:** Bitbucket sends an HTTP event to an external system; a webhook **does not automatically run** scripts in the repository.
- **Runner:** infrastructure/agent executing steps, which may be Bitbucket-managed cloud or a self-hosted runner configured via `runs-on`.
- **Pull request / merge checks:** review requirements and code merge conditions, which may rely on build results but are not the pipeline itself.

In this first lesson, **there is no need to create webhooks, install runners, or connect production environments**. You only need a sandbox repository with write permission and the default execution environment.

## 2. Preparing Before Enabling Pipelines

### 2.1. Input Prerequisites

Use an existing Git repository with at least one commit and a non-empty `README.md` file. Example:

~~~text
Workspace: team-platform
Repository: ci-sandbox
Visibility: Private
Default branch: main
Working branch: feature/first-pipeline
Files:
  README.md
  src/                 # optional
~~~

Conditions to verify:

1. You are logged into the correct Atlassian account and workspace.
2. The practice repository is on **Bitbucket Cloud** and you have **Write** permission to commit the YAML file.
3. If toggling Pipelines in Repository settings is required, the operator has **appropriate repository admin permissions**; do not request Admin unnecessarily for tasks only needing Write.
4. The practice branch permits commits; if `main` is protected, use a separate branch and PR.
5. The workspace still has Pipelines entitlement and is not blocked by quotas or organizational policies.
6. The initial script content contains no secrets, deployment commands, or writes to external systems.

**Cost/quotas:** Each running step can consume build minutes; Bitbucket plans have different build minute quotas, storage limits, and concurrency levels. Limits and pricing may change, so check `Workspace settings → Pipelines` or your current plan management page before running repeated trials. Do not create commit loops solely to test pipelines on a shared workspace.

### 2.2. Why Use a Separate Branch?

`bitbucket-pipelines.yml` is **executable code** running with CI privileges. A small change in YAML can add commands to download dependencies, access secrets, call APIs, or deploy. Therefore, if the repository uses branch restrictions and reviews:

~~~text
main (integration branch; may be protected)
 |
 +-- feature/first-pipeline
       |
       +-- commit: ci: add first Bitbucket pipeline
       |
       +-- pull request → review → merge into main
~~~

When YAML only exists on a test branch, that branch's pipeline definition serves only that test branch. You do not need to merge into `main` first to observe the branch pipeline; however, ensure Pipelines is enabled and not blocked by policy.

## 3. Enabling Pipelines on Bitbucket Cloud

### 3.1. Method 1 — Using the UI Setup Wizard

Atlassian currently guides initialization with a wizard:

1. Open the **sandbox repository** on Bitbucket.
2. Select **Pipelines** from the repository navigation bar.
3. If the repository is unconfigured, select **Create your first pipeline**.
4. Choose a suitable **template** or **Start from scratch** to write YAML from zero.
5. Wait for the YAML editor to appear; verify the filename `bitbucket-pipelines.yml`.
6. Replace the template content with the minimal example in Section 4 if this is a sandbox only verifying README.
7. Review the branch and content, then use the save/commit action provided by the wizard.
8. Reopen **Pipelines** to check the first run or trigger manually if no run exists.

**Warning when switching templates:** Selecting a new template may **overwrite content** currently being edited in the editor. If the repository already has team-maintained YAML, do not select a new template carelessly.

In some UI versions, the wizard displays a button to create/run the first pipeline, such as **Run initial pipelines**. If visible, choose the right branch and `default`, then run; do not assume every UI version runs automatically immediately upon clicking Commit.

### 3.2. Method 2 — Enabling in Repository Settings

When you want to create the file manually via Git or the Pipelines screen cannot start yet:

1. Inside the repository, select **More actions (…) → Settings** or **Repository settings**.
2. Open the **Pipelines → Settings** section.
3. Find the **Enable Pipelines** option; turn it on for the repository if disabled and you have appropriate permissions.
4. Confirm settings are saved; return to **Source** or **Pipelines**.
5. Create `bitbucket-pipelines.yml` at the repository root using the web editor or local Git.
6. Commit to the test branch; inspect the run on the Pipelines page, or select **Run pipeline** if manual start is needed.

**Two distinct actions:** Enabling the feature in Repository settings and committing the YAML file are two separate requirements. Having `bitbucket-pipelines.yml` while the feature is disabled will not automatically create runs on push. Conversely, enabling Pipelines without a valid YAML definition on the target revision is not enough for CI to execute.

### 3.3. Verifying the Right Repository Is Enabled

After enabling, confirm:

- You are viewing the right workspace/repository, not a fork or a similarly named production repo.
- The Pipelines section no longer shows incomplete initialization prompts.
- **Source** on the test branch contains `bitbucket-pipelines.yml` at the root.
- You can open the runs list or **Run pipeline** button once valid YAML exists.
- Permissions and billing/quota allow running a test step.

## 4. Writing Your First bitbucket-pipelines.yml

### 4.1. Where Must the File Be Located?

Correct location:

~~~text
ci-sandbox/
├── README.md
├── bitbucket-pipelines.yml   <-- repository root
└── src/
~~~

**Wrong locations:**

~~~text
ci-sandbox/
├── .bitbucket/
│   └── bitbucket-pipelines.yml   <-- not root
└── scripts/
    └── bitbucket-pipelines.yml   <-- not root
~~~

The exact filename is `bitbucket-pipelines.yml` (hyphenated, `.yml` extension). Misnaming it `bitbucket-pipeline.yml`, `bitbucket-pipelines.yaml`, or placing it in a subdirectory will not establish the default configuration per Bitbucket guidance.

### 4.2. Minimal YAML with a Real Check

Use the following configuration on a sandbox repo with a non-empty `README.md`:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Verify README
        script:
          - echo "Hello from Bitbucket Pipelines"
          - echo "Build for $BITBUCKET_BRANCH"
          - test -s README.md
          - echo "README exists and is not empty"
~~~

Explanation of each part:

| Setting | Purpose |
| --- | --- |
| `image: alpine:3.22` | Selects a lightweight Linux image for simple shell commands |
| `pipelines:` | Declares the section containing pipeline definitions |
| `default:` | Runs on branch pushes without another branch-specific definition |
| `- step:` | An execution unit running inside a container |
| `name: Verify README` | Step name displayed on the Pipelines page |
| `script:` | List of shell commands executed sequentially |
| `echo ...` | Prints messages and branch info without touching production |
| `test -s README.md` | Returns exit code 0 if the file exists and is non-empty; non-zero otherwise |
| `BITBUCKET_BRANCH` | Environment variable provided by Pipelines for branch runs |

**Why choose `test -s README.md`?** A first lesson should have a real check that can also be intentionally broken on the sandbox to learn log reading. With a non-empty README, the step succeeds. If the file is missing or empty, `test` returns a non-zero exit code; the step stops and the pipeline reports failure.

**Do not confuse image with source code.** The Docker image is the execution environment containing the shell/tools; the repository is cloned into the environment when the step runs per default clone behavior. If code requires Node, Java, or Python, pick an image matching that runtime.

### 4.3. Essential YAML Syntax Rules

- **Use spaces only for indentation**; never use Tabs.
- Indent consistently, e.g., two spaces per level, indenting `name`/`script` beneath `step`.
- `script` is a **sequence**, so each command follows a `-`.
- `pipelines` is at the root level; `default` sits inside `pipelines`, not at the same level.
- Preserve exact uppercase/lowercase spelling of YAML key names.
- Shell commands containing `:` followed by a space or special YAML characters should be **quoted in full** so YAML does not parse them as another structure.
- Avoid putting secrets inside `script` strings; use secured variables or an appropriate identity solution.

**Incorrect** example due to structure and indentation:

~~~yaml
pipelines:
default:
- step:
  name: Wrong indentation
  script:
  - echo "This file is not structured correctly"
~~~

**Correct** example:

~~~yaml
pipelines:
  default:
    - step:
        name: Hello world
        script:
          - echo "This structure is valid"
~~~

If using a YAML validator, pick a tool checking the **exact Bitbucket Pipelines schema**, not just a generic YAML syntax validator. A generic YAML validator may confirm syntax validity without knowing whether a key like `scripts` instead of `script` violates the Pipelines schema.

### 4.4. Two Ways to Create the File: Web and Local Git

**Method A — On the website:**

1. Open repository → **Source**, select branch `feature/first-pipeline`.
2. Choose **Add file** or the file creation option from Source.
3. Name it `bitbucket-pipelines.yml` at the root.
4. Paste the valid YAML example from Section 4.2.
5. Use YAML syntax highlighting if available and inspect the diff before committing.
6. Set commit message `ci: add first Bitbucket pipeline`.
7. Commit; return to Source to verify the file is on the right branch.

**Method B — Via local Git:**

~~~bash
# Inside a local clone of the sandbox repository.
git status
git switch -c feature/first-pipeline

# Use your editor to create bitbucket-pipelines.yml
# at the root following the example in Section 4.2.

git diff -- bitbucket-pipelines.yml
git add bitbucket-pipelines.yml
git commit -m "ci: add first Bitbucket pipeline"
git push -u origin feature/first-pipeline
~~~

If the branch already exists, use `git switch feature/first-pipeline` instead of `git switch -c`. If the repo already has a YAML file or others are working on that branch, do not overwrite it for practice.

In both methods, **committing on a branch other than `main` does not modify `main`**. CI configuration changes should go through a PR/code review before integrating into protected branches.

## 5. Running Your First Pipeline

### 5.1. Automatic Trigger on Push

Once Pipelines is enabled and a commit containing a valid YAML file is pushed to a branch, the `default` definition can automatically create a run for that push (assuming no specialized `branches` rule overrides it and it is not blocked by policy/skip markers).

With the example above:

~~~text
Source branch: feature/first-pipeline
Commit: ci: add first Bitbucket pipeline

Expected outcome:
  Pipeline: default
  Step: Verify README
  echo Hello from Bitbucket Pipelines
  test -s README.md
  Step: Successful (if README is non-empty)
~~~

You may see **Pending** or **In progress** status before completion. If CI does not run, do not guess the cause: open the Pipelines page and check trigger failure reasons in Section 10.

### 5.2. Manual Run via the UI

Atlassian supports running pipelines through the UI. When no run appears yet:

1. Open repository → **Pipelines**.
2. Select **Run pipeline**.
3. Select branch `feature/first-pipeline`.
4. Select pipeline `default` or the matching definition.
5. Click **Run**.
6. Open the newly created run to view the result.

To run manually from the Branches page: choose the branch, open the `…` menu, and look for **Run pipeline for a branch**. You can also run from a commit on the Commits page. Your account needs appropriate permissions; Atlassian documentation requires **Write permission** for manual triggers.

**Note:** Manual runs still execute the YAML content and can consume build minutes, secrets, or resources if configured in YAML. Only run safe sandbox configurations; never click Run on a production repository without checking first.

### 5.3. Tracking Status on the Pipelines Page

| Status You May See | How to Interpret |
| --- | --- |
| **Pending** | Bitbucket is preparing the environment/waiting to execute |
| **In progress** | Pipeline/step is currently running |
| **Successful** | Required steps completed per configuration |
| **Failed** | A step had a failing command |
| **Error / System error** | Configuration or service issue requiring investigation |
| **Stopped** | Run was halted |
| **Paused** | Flow paused/waiting on a condition, e.g., deployment |

Status names may differ between the UI and REST API. In this lesson, the pass criterion is a **Successful completed run** with logs showing the commands of `Verify README`.

### 5.4. Reading Logs to Find the Root Cause

1. Go to **Pipelines** and select the run matching your branch/commit.
2. Select the `Verify README` step.
3. In the **log view**, expand command groups to view stdout/stderr.
4. Locate the first command reporting an error or returning a non-zero exit code.
5. Verify image, branch, cloned files, and filenames in the logs.
6. After fixing on the branch, push a new commit and observe the new run.

Example expected output (illustrative, not a real log):

~~~text
+ echo "Hello from Bitbucket Pipelines"
Hello from Bitbucket Pipelines

+ echo "Build for $BITBUCKET_BRANCH"
Build for feature/first-pipeline

+ test -s README.md

+ echo "README exists and is not empty"
README exists and is not empty

Step finished successfully
~~~

**Distinguishing YAML errors from script errors:** If YAML cannot be parsed, the pipeline may report a configuration error before creating a step. If the step starts but `test -s README.md` fails, that is a **command logic error** or missing file in the build workspace, not necessarily invalid YAML.

## 6. Understanding Triggers to Avoid Running the Wrong Pipeline

Once your first pipeline works, you will encounter different trigger types. This is an introduction to reading YAML and avoiding redundant jobs, not an advanced deployment guide.

### 6.1. Five Primary Options

| Configuration Key | When It Runs | Notes |
| --- | --- | --- |
| `default` | Push to a branch not matching a `branches` config | Does not run automatically for tag pushes |
| `branches` | Push to a branch matching name/pattern | Can define a separate build for `main` |
| `pull-requests` | PR created or updated matching pattern | Can run alongside `default`/`branches`, causing two pipelines |
| `tags` | Push creating a matching Git tag | Commonly used for release workflows, not needed in lesson one |
| `custom` | Run manually or on a schedule | Does not run automatically on ordinary pushes |

### 6.2. Example Differing Only by Trigger, Same Basic Step

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Verify on other branches
        script:
          - test -s README.md

  branches:
    main:
      - step:
          name: Verify main
          script:
            - test -s README.md

  pull-requests:
    '**':
      - step:
          name: Verify pull request
          script:
            - test -s README.md

  custom:
    check-readme:
      - step:
          name: Manual README check
          script:
            - test -s README.md
~~~

Reading the example:

- Push `main` → matches `branches.main`, does not run `default` for the same branch.
- Push `feature/first-pipeline` (no specific branch rule) → runs `default`.
- Create/update PR from feature branch → may additionally run `pull-requests.'**'`; this is how **two runs** are produced if a commit triggers both default and PR rules.
- `custom.check-readme` → runs only when invoked manually or on a preset schedule.

**Important characteristic of PR pipelines:** Bitbucket attempts to merge the destination branch into the working branch for the check build; if merging cannot be performed, the pipeline may stop. Atlassian documentation notes that PRs from a **forked repository** do not trigger PR pipelines under the mechanism described for internal repositories.

For your first lesson, **use only `default`**. Do not add all triggers unless needed, as doing so increases run counts and build minute consumption.

### 6.3. Commit Messages and Special Events

- `[skip ci]` or `[ci skip]` in a commit message can prevent automatic CI triggers per documentation; **do not use** them to evade team merge checks.
- If a single `git push` sends multiple commits at once, Bitbucket may only build the HEAD commit of that push, not every intermediate commit.
- Pushing too many refs in one operation may fail to trigger as expected due to product limits.
- Missing YAML on the selected revision or non-matching triggers → no automatic run may occur.

## 7. Extending the Example by Project Language

### 7.1. Node.js Example with package-lock

When a repository contains `package.json`, `package-lock.json`, and a working `npm test` script, you can use:

~~~yaml
image: node:22-alpine

pipelines:
  default:
    - step:
        name: Install and test
        caches:
          - node
        script:
          - npm ci
          - npm test
~~~

Here:

- `image` includes Node.js/npm.
- `npm ci` installs dependencies from the lockfile, typically suitable for reproducible CI.
- `npm test` executes the test script declared in package.json.
- `caches: - node` helps reuse dependency caches when suitable; caching does not replace `package-lock.json`.

**Do not copy verbatim if the project lacks a lockfile or test script.** If `npm ci` or `npm test` fails, inspect the source and package metadata before editing YAML.

### 7.2. Python Example with pytest

If the repo has `requirements.txt` containing `pytest` and necessary dependencies:

~~~yaml
image: python:3.12-slim

pipelines:
  default:
    - step:
        name: Python tests
        script:
          - python -m pip install --no-cache-dir -r requirements.txt
          - python -m pytest -q
~~~

Installing dependencies on every run can slow builds down; later lessons cover caches, artifacts, and image optimization. Do not invoke `pytest` if the repository has no tests yet; a green pipeline without real checks provides little value.

### 7.3. Why Not Put Deploy Commands in the First Lesson?

Putting `docker push`, `kubectl apply`, or cloud update commands immediately into `default` causes **every push** to certain branches to potentially impact external systems unexpectedly. A first CI pipeline should only **read code, validate, and test**.

When a team needs CD, they must additionally design:

- Appropriate branch/tag and trigger conditions.
- Deployment environments, permissions, and approvals.
- Secure variables, OIDC, or short-lived credential methods.
- Images, artifacts, registries, runners, networking, and rollback.
- Code review and merge checks for CI/CD configurations.

## 8. Security Starting from the First Pipeline

### 8.1. YAML in the Repository Is Executable Code

Anyone permitted to edit `bitbucket-pipelines.yml` can alter CI commands. If the pipeline has permission to read secrets, that person could attempt to write commands exposing data. Therefore:

1. Protect integration branches using branch restrictions where appropriate.
2. Route YAML changes through pull requests reviewed by maintainers/DevOps.
3. Restrict who can edit YAML and who can merge.
4. Use merge checks to control builds, approvals, and tasks where plans/policies allow.
5. Do not give experimental workflows production credentials automatically.

### 8.2. Variables and Secured Variables

Bitbucket Pipelines supports environment variables at multiple scopes:

| Variable Scope | Common Management Path | Used For |
| --- | --- | --- |
| **Workspace variables** | Workspace settings → Pipelines → Workspace variables | Values shared across multiple repositories |
| **Repository variables** | Repository settings → Pipelines → Repository variables | Configuration specific to one repository |
| **Deployment variables** | Repository settings → Pipelines → Deployments | Secrets/config per test, staging, production |
| **Default variables** | Provided by Bitbucket per run | Branch, commit, workspace, build number |

Sensitive variables must be marked **Secured** upon creation. Bitbucket supports masking values in logs, yet **masking does not prevent every type of leak**. Never use commands like `env`, `printenv`, or `set -x` to dump environments containing secrets. Never put secrets in YAML, Git history, artifacts, or PR comments.

In the first example, only the built-in variable `BITBUCKET_BRANCH` is used; **do not create API tokens or SSH keys**. If a newcomer asks for a token to run `echo`/`test`, they may be confusing Git access with build credentials.

### 8.3. Pipelines, PRs, and Trusted Environments

- PR source code and YAML may not yet be reviewed, so never trigger production deployments from PR builds alone.
- Separate test execution permissions from deployment permissions.
- Choose images from trusted sources; for critical pipelines, consider pinning images by digest to limit unintended changes.
- Do not grant containers or self-hosted runners unnecessary privileges.
- Review changes involving `bitbucket-pipelines.yml` as security-impacting code changes.

### 8.4. Quotas and Resource Behavior

Pipelines consumes build minutes and has limits on concurrent runs, step duration, artifacts, and storage depending on plan. Do not assume a green build consumes zero resources. When debugging, avoid repeated reruns; check logs before deciding to rerun.

## 9. Connecting to Pull Requests and Merge Checks

A first CI pipeline is only **automated verification evidence**. In a team workflow:

1. A developer creates a branch and commits code and YAML.
2. Bitbucket runs checks if triggers match.
3. Assigned reviewers open the PR, inspect the diff, and view build status.
4. If the build Failed, the author fixes the issue and pushes a new commit.
5. If the build is Successful, reviewers still check logic and security.
6. Users with merge permission merge only when appropriate merge checks and branch restrictions pass.

Example acceptance matrix:

| State | Ready to Merge Immediately? | Reason |
| --- | --- | --- |
| YAML parse error | **No** | Has not proven CI jobs can run |
| Pipeline Failed | **No** | Automated tests/checks are failing |
| Pipeline Successful but unreviewed | **No** | Lacks human approval |
| Pipeline Successful and reviewed | **Depends on policy** | Requires sufficient approvals, resolved tasks, merge permission, and enforced checks |
| No build because Pipelines disabled | **Should not count as pass** | Absence of build status is different from a passing build |

Atlassian distinguishes recommended merge checks from **mandatory/enforced** checks depending on plan and settings, where enforcement capabilities often belong to **Bitbucket Cloud Premium**. Adding reviewers or pipelines alone does not automatically block merges; administrators must configure appropriate branch protections.

## 10. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **Pipelines** menu item missing | Missing permissions, viewing wrong repository, or different interface | Verify Bitbucket Cloud, repository, and role; check Repository settings |
| Pipelines shows not enabled | Feature toggle is off | Authorized user enables at Repository settings → Pipelines → Settings |
| Enabled but no runs appear | YAML not committed, misplaced file, no triggering event | Check Source root and branch; try Run pipeline on sandbox |
| `bitbucket-pipelines.yml` not recognized | Wrong name, wrong extension, not at root, or absent in target revision | Check exact name, commit hash, and branch |
| `YAML parse error` | Tabs used, bad indentation, `:` interpreted as mapping | Use spaces, validator/schema, inspect reported line |
| `script must be a list` | `script` lacks proper list of commands | Write `script:` followed by indented `- command` lines |
| `test -s README.md` fails | README missing or empty in running branch | Open branch/commit Source and verify file |
| `command not found` | Image lacks tool or wrong PATH | Pick an image with required runtime or install dependencies appropriately |
| `npm ci` fails | Missing lockfile, dependency mismatch, or wrong Node image | Check package-lock, package.json, and install logs |
| Build does not run on push | Trigger mismatch, `[skip ci]`, multiple commits/refs in push, or Pipelines off | Check HEAD YAML and Pipelines page |
| Two builds appear for one PR | `default`/`branches` and `pull-requests` both match | Review trigger design, keep only needed runs |
| Cannot run manually | Missing Write permission or quota/policy limit | Ask owner to check permissions and quotas |
| Pipeline Pending too long | Waiting for environment or compatible runner | Check queue and runner labels if self-hosted |
| Build Failed with credential error | Missing secret, wrong scope, or environment not granting it | Check secured variable and permissions; never print secret values |
| Step stopped due to quota limit | Out of build minutes or plan limit | Check usage/billing with workspace admin |
| PR lacks expected status | Run hasn't started, different commit, or check config | Match branch, commit hash, and current status |

**Short debugging checklist:**

~~~text
1. Right repo / branch / commit?
2. Is Pipelines ENABLED?
3. Is YAML at ROOT with exact filename?
4. Does the YAML trigger on that commit match?
5. Is YAML valid and step/image right?
6. Open Pipelines → run → step → log.
7. Which command exited non-zero?
8. Make minimal fix, commit to branch, observe new run.
~~~

Do not try to fix failures by disabling merge checks, granting broad Admin permissions, or adding production secrets. That hides symptoms instead of fixing CI issues.

## 11. Practice Lab A — Running Your First Pipeline Successfully

### 11.1. Preparation

You need a **sandbox** repository containing a `README.md` with a few lines of text, Write permission, Pipelines allowed, and branch `feature/first-pipeline`. If no repo/permission is available yet, read this section as a process walkthrough rather than touching production environments.

### 11.2. Steps

1. Open the repository and confirm the right workspace/repository.
2. Enable Pipelines via the wizard or Repository settings per Section 3.
3. Create/switch to `feature/first-pipeline`.
4. Create `bitbucket-pipelines.yml` at the root and paste the minimal YAML from Section 4.2.
5. Inspect the diff, enter commit message `ci: add first Bitbucket pipeline`, then commit/push.
6. Go to **Pipelines**; verify there is a run for the corresponding branch.
7. If needed, select **Run pipeline → Branch → default → Run**.
8. Open step `Verify README` and read the logs.
9. Confirm `test -s README.md` completes and the run is **Successful**.
10. Record the run/commit link in internal study notes without exposing private repo URLs publicly.

### 11.3. Acceptance Evidence

| Evidence | Expected |
| --- | --- |
| Feature toggle | Pipelines enabled on the right repository |
| YAML file | Located at root, exact name, committed |
| Branch | Run triggered from `feature/first-pipeline`, not directly editing production branch |
| Image | Alpine container starts cleanly |
| Step | `Verify README` appears on the run page |
| Log | Contains both `Hello`/`README exists` messages |
| Exit code | Commands complete without error |
| Status | **Successful** |
| Security | No tokens, passwords, or deployment commands present |

## 12. Practice Lab B — Intentionally Causing a Failure to Practice Reading Logs

**Perform on sandbox only.** After achieving a green run:

1. On the practice branch, change `test -s README.md` to `test -s DOES_NOT_EXIST.md`.
2. Commit with message `ci: practice reading failed build`.
3. Push to the branch and open the new run.
4. Locate the `test -s DOES_NOT_EXIST.md` line in the logs.
5. Confirm the run is **Failed** because the file does not exist.
6. Revert the YAML back to `test -s README.md`, commit `ci: restore working README check`.
7. Push and confirm the next run is **Successful**.

Through this lab, you clearly observe:

- YAML can be **valid** while the script still fails.
- A Failed pipeline does not necessarily indicate an infrastructure error.
- The author must fix the source or config and rerun checks.
- A **new green run** is accurate evidence, rather than assuming an old run fixes itself.

Do not intentionally introduce failures on repositories with automated deployment pipelines triggered after tests or on release branches.

## 13. Discussion Scenarios

### Scenario 1 — YAML Is in the PR but There Is No Build

Lan adds `bitbucket-pipelines.yml` to a new branch and opens a PR. The reviewer sees no pipeline.

Questions to verify:

1. Is Pipelines enabled on the repository?
2. Is the file at the root of the source branch and committed?
3. Are appropriate `default` or `branches` triggers configured?
4. Does the commit contain `[skip ci]`?
5. Is the run Pending, quota-limited, or untriggered due to push rules?

**Conclusion:** Do not treat a PR as "CI passed" when no build exists; investigate why the status is missing.

### Scenario 2 — Green Tests but a Security Risk

A PR edits `bitbucket-pipelines.yml` to download code from an external URL and run a shell script. Existing tests stay green.

**Analysis:** A green run does not prove the new script is safe. DevOps/Security reviewers must assess the source, container privileges, secrets, runner, networking, and company policy compliance.

### Scenario 3 — Two Pipelines Run When Creating a PR

A repository has `default` and `pull-requests`. After a developer pushes a commit to the PR, two runs appear.

**Analysis:** Both trigger types can fire together. Identify the purpose of each run and optimize YAML; do not jump to assuming Bitbucket is broken or turn off all CI to save minutes.

### Scenario 4 — Changing the Image Breaks the Build

A team replaces `image: alpine:3.22` with an image lacking `sh` or tools needed by the script.

**Analysis:** Build containers must have the appropriate runtime/tools. Chosen images must match script requirements; prefer trusted images, pin versions, and review updates.

## 14. Self-Check Questions

1. How does Bitbucket Pipelines differ from webhooks and self-hosted runners?
2. Why must `bitbucket-pipelines.yml` be placed at the repository root?
3. If Pipelines is only enabled in settings without YAML yet, what is missing?
4. In minimal YAML, what roles do `image`, `default`, `step`, and `script` perform?
5. Why can Tab indentation cause YAML to be rejected?
6. Which branches does `default` run on, and why doesn't it automatically run for tag pushes?
7. How can a `pull-requests` configuration create duplicate runs alongside `default`?
8. Why is `test -s README.md` a real test rather than just a print command?
9. How do you distinguish whether a pipeline Failed due to YAML parsing or a script exit code?
10. When should `custom` be used instead of `default`?
11. Why should API tokens not be placed inside `bitbucket-pipelines.yml`?
12. Does a Successful run guarantee a pull request is authorized to merge? Why or why not?

## 15. Completion Checklist

- [ ] I selected the right sandbox repository in the workspace.
- [ ] I understand the Write/Admin permissions needed for different operations.
- [ ] I enabled Pipelines or understand how to enable it in the current UI.
- [ ] I have a dedicated practice branch and a non-empty README file.
- [ ] I created `bitbucket-pipelines.yml` **at the root** with valid YAML structure.
- [ ] I understand the meaning of `image`, `default`, `step`, and `script`.
- [ ] I know how to commit/push and open **Pipelines → run → step → log**.
- [ ] I verified a **Successful** run on the sandbox.
- [ ] I can distinguish default, branches, pull-requests, tags, and custom triggers.
- [ ] I practiced or can explain how to find the root cause of a Failed run.
- [ ] I know build minute limits and avoid uncontrolled trial runs.
- [ ] I do not store secrets in YAML/logs; significant CI changes require code review.
- [ ] I understand Pipelines supports reviews/merge checks but does not replace human code evaluation.

## Official References

- [Atlassian Support — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/): explains integrated CI/CD, Docker containers, and configuration file location.
- [Atlassian Support — Configure your first pipeline](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/): walkthrough to enter Pipelines, pick a template or Start from scratch, and edit YAML.
- [Atlassian Support — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): reference table of keys and YAML structure.
- [Atlassian Support — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `step`, `script`, image, caches, services, artifacts, and build options.
- [Atlassian Support — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): default/branches/pull-requests/tags/custom and trigger behavior.
- [Atlassian Support — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): running pipelines manually and custom triggers.
- [Atlassian Support — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): reading run status and step logs.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): built-in variables, repository/workspace/deployment variables, and secured variables.
- [Atlassian Support — Limitations of Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/): build minutes, resources, concurrency, and push limits.
- [Atlassian Support — Troubleshooting Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-bitbucket-pipelines/): catalog of common CI/CD errors.
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): connecting build statuses to review and merge conditions.

> **Remember:** **Enable Pipelines → create `bitbucket-pipelines.yml` at root → commit on allowed branch → view run and logs → verify Successful → open PR/review when ready.** Start with a safe, small, repeatable check before adding dependencies, secrets, runners, or real deployments.
