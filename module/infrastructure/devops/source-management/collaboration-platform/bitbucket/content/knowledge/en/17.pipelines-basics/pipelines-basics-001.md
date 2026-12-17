# Role and Scope of Bitbucket Pipelines on Cloud

> **Chapter:** Pipelines Basics  
> **Module:** `COLLABORATION_BITBUCKET` — learn how to organize team development collaboration on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security measures to manage code changes and releases across a team.  
> **Scope:** Explains the role, components, triggering mechanisms, operational limits, and responsibility boundaries of **Bitbucket Pipelines in Bitbucket Cloud**. Example workspaces, repositories, branches, and deployment commands are hypothetical data intended only for a practice environment.

A payment service development team works on Bitbucket Cloud. Developers may run unit tests successfully on their laptops, yet after pushing code, teammates encounter failures due to differences in dependencies, operating systems, or configurations. A pull request (PR) might get approved even though the latest build has not been tested. During release, the team must also control who is allowed to push which version to staging or production.

**Bitbucket Pipelines** addresses an important part of these problems by providing a **CI/CD service integrated with Bitbucket Cloud repositories**: when a matching event occurs, Bitbucket reads the configuration file version-controlled alongside the code, provisions a runtime environment, and executes build, test, or deployment commands. Results and logs are linked to the run/commit, giving developers and reviewers visibility into technical evidence.

However, Pipelines **does not mean** every change is already safe, **does not automatically force** reviewers to approve, and **does not automatically protect** the `main` branch from direct pushes. It is one link in the chain: **Git → testing → review → merge policy → release**.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Explain CI, CD, and the purpose of Bitbucket Pipelines in team development collaboration on Cloud.
2. Identify the **inputs**, **execution environment**, **outputs**, and **integration points** of a pipeline.
3. Distinguish between the scopes of **repository**, **branch**, **pull request**, **tag**, **deployment environment**, and **workspace variables/runners**.
4. Identify the roles of `bitbucket-pipelines.yml`, `pipelines`, `step`, `script`, `image`, `cache`, `artifacts`, `services`, and `runner`.
5. Choose the right start conditions: `default`, `branches`, `pull-requests`, `tags`, `custom`/schedule; recognize the conditional `triggers` mechanism supported in Cloud.
6. Describe the relationship between build status, Code Insights, pull request reviews, merge checks, and branch permissions.
7. Configure and observe a simple pipeline, and understand why steps do not automatically share a filesystem.
8. Recognize limits regarding build minutes, runners, Linux/Windows/macOS environments, forks, and costs.
9. Design a basic pipeline that does not expose secrets or grant excessive production permissions.
10. Explain why a `PASSED` pipeline is important evidence, yet insufficient on its own to decide on merging or deploying.

**Lab prerequisites:** A Bitbucket Cloud account with appropriate permissions on a **sandbox** repository; understanding of Git branches/commits, YAML, and basic shell commands. Node.js examples require a repository with `package.json`, `package-lock.json`, and corresponding scripts; if unavailable, use the safe `echo` example in Section 8.

## 2. CI and CD: Where Does Pipelines Fit in the Workflow?

**Continuous Integration (CI)** is the practice of integrating code frequently and running automated checks to detect defects early. **Continuous Delivery** keeps tested versions in a state ready to be released according to process; **Continuous Deployment** goes further, deploying automatically when defined conditions are met. A pipeline can serve CI, CD, or both, but labeling it "CD" does not automatically turn it into a safe release process.

```text
Developer
   │
   │ git commit / git push
   ▼
Bitbucket Cloud repository
   │
   ├── Branch or pull request is updated
   │
   ▼
Bitbucket Pipelines
   ├── Check out code by commit/ref
   ├── Prepare image/runtime/runner
   ├── Install dependencies
   ├── Lint / unit test / integration test / build
   ├── Generate status, logs, artifacts, reports
   └── (If designed) deploy staging/production
                   │
                   ▼
       Pull request + build status
                   │
            Human code review
                   │
            Merge checks / permissions
                   │
                   ▼
           Merge and release
```

In a team using pull requests, a pipeline is useful **before** merging: reviewers see test results on the proposed code change. After merging, another pipeline can package artifacts or deploy according to the organization's workflow.

### 2.1. Key Benefits

| Benefit | Manifestation in the team | What still needs control |
| --- | --- | --- |
| Repeatable testing | Every commit goes through the same test commands | Are tests sufficient in quality and coverage? |
| Early defect detection | Red builds appear before or inside the PR | Reviewers must analyze the root cause |
| Transparency | Logs, commit SHA, and run timestamps are stored | Logs may lack context or contain sensitive data |
| Automated packaging | Builds packages/containers from verified code | Requires managing dependencies, images, artifact provenance |
| Release support | Runs deployment when authorized | Requires environment permissions, secrets, and rollback |
| Reduced manual work | Developers do not have to run identical commands manually | Requires controlling costs, quotas, and CI failures |

### 2.2. Pipelines Does Not Mean Everything Runs Automatically

When creating the YAML file, only configured **start conditions** create pipeline runs. `custom` typically runs when triggered manually or on a schedule; manual steps require an authorized user to start them; a deploy job may require approval. Conversely, a single push can trigger **multiple** pipelines if overlapping conditions are defined.

**CI is a way to gather evidence**, not a replacement for branch restrictions, code review, threat modeling, manual testing, or risk acceptance decisions.

## 3. What Bitbucket Pipelines Is, and What It Is Not

According to Atlassian documentation, Pipelines is an **integrated CI/CD service built into Bitbucket Cloud**, configured via the **`bitbucket-pipelines.yml` file at the repository root**. Bitbucket can spin up execution containers on Cloud infrastructure for you; it also supports self-hosted runners.

### 3.1. Distinguishing Common Components

| Tool/Concept | Primary Role | Should Not Be Confused With |
| --- | --- | --- |
| **Bitbucket repository** | Stores Git commits, branches, tags, and configuration files | Build execution environment |
| **Bitbucket Pipelines** | Orchestrates CI/CD commands upon events | Human reviewers or Git permission systems |
| **`bitbucket-pipelines.yml`** | YAML file describing execution steps and trigger conditions | The sole build script; YAML often invokes other scripts |
| **Pipeline run** | A single execution with commit, config, status, and logs | A permanently existing branch |
| **Step** | Unit that runs commands in its own environment | A single shell command |
| **Pipe** | Packaged integration component for reusable tasks | All of Bitbucket Pipelines |
| **Runner** | Where steps execute: Cloud or self-managed infrastructure | Webhook receiver |
| **Build/commit status** | CI state attached to a commit/PR | Merge permission or approval |
| **Code Insights** | Code analysis reports/annotations from integrated tools | Automatically blocking merge via report alone |
| **Merge checks** | Conditions a PR must satisfy before merge, depending on enforcement mode | Compiler/test runner tools |
| **Branch restrictions** | Restricts who can push/merge to branches | Pipeline script |
| **Webhook** | Sends HTTP callbacks to external systems on events | Mandatory mechanism for internal Pipelines to run |

### 3.2. Differences from Jenkins or GitHub Actions

An external CI system like Jenkins can also clone Git from Bitbucket and run tests. Pipelines is convenient because it integrates natively with **Bitbucket Cloud repositories, commits/PRs, deployment environments, and UI logs**. Jenkins may be suitable when an organization already has complex CI infrastructure, specialized plugins, or deeper runtime control requirements.

It is not mandatory for each repository to use only **one** CI system. However, having multiple systems run the same test suite increases cost and causes noise if the **authoritative build status source before merge** is not clearly defined.

## 4. Scope of Pipelines: What Belongs to the Repository vs. the Workspace?

### 4.1. The Primary Scope Is the Repository

`bitbucket-pipelines.yml` resides at the **root of the Git repository**; different branches can contain **different versions of the YAML**. When a commit/branch is run, Bitbucket uses the configuration corresponding to the pipeline context. Editing YAML on a feature branch does not immediately alter the YAML on `main`.

```text
Workspace: commerce-team
  │
  ├── Repository: payment-api
  │     ├── main
  │     ├── develop
  │     └── bitbucket-pipelines.yml
  │
  └── Repository: storefront-web
        └── bitbucket-pipelines.yml (different definition)
```

Each repository can define its own image, CI steps, trigger conditions, and deployments. If multiple repositories want to reuse logic, you must design scripts, container images, pipes, or supported shared configuration capabilities; **do not** assume adding a YAML file at the workspace level automatically becomes a pipeline for all repositories.

### 4.2. The Workspace Provides Governance and Resource Scope

The Bitbucket Cloud workspace is where users, groups, usage quotas, and certain shared resources such as **workspace variables** or runners (depending on configuration) are managed. CI runs remain linked to a specific repository/pipeline run.

| Scope | Configuration Examples | Effect |
| --- | --- | --- |
| Workspace | Shared variables, quota/build minutes, runner management | Serves multiple repositories according to permissions |
| Repository | Enable Pipelines, YAML, repository variables, SSH keys | Defines CI behavior of the repository |
| Branch/tag/PR | `branches`, `tags`, `pull-requests` | Selects which refs/events cause the pipeline to run |
| Step | `image`, `script`, `caches`, `services`, `size` | Specifies the environment and concrete tasks |
| Deployment environment | `deployment: staging/production`, secrets, and permissions | Governs deployment steps per environment |

Repository **Write** permission can allow editing the YAML file via PR/commit depending on branch restrictions. Because YAML can run commands and read scoped environment variables, **modifying YAML is a sensitive change requiring review**, not merely editing a text file.

### 4.3. A Pipeline Does Not Automatically Have Production Permissions

A successful pipeline run may only produce an artifact in CI. To deploy to a target system, you must add appropriate commands or pipes, an authorized identity/credential, and an allowed environment. Repository access does not automatically grant write access to a cloud account or Kubernetes cluster.

## 5. From Git Push to a Pipeline Run

### 5.1. Basic Execution Cycle

1. A developer pushes a commit to Bitbucket, or another configured event occurs.
2. Bitbucket determines the appropriate pipeline definition in YAML.
3. Creates a **pipeline run** linked to the repository, ref, commit, and trigger actor/event details.
4. Prepares the execution environment (Cloud-hosted or an appropriate runner).
5. Fetches source code, starts the step, and executes `script` commands sequentially within the step.
6. If the step succeeds, runs the next step as defined; if it fails, the pipeline typically stops or transitions status per error-handling configuration.
7. Stores status, logs, and artifacts according to features/configuration.
8. Displays results in **Pipelines** and potentially in the **Commit/PR** context.

Example:

```text
Push feature/payment-timeout at commit SHA abc123
       │
       ▼
Pipeline run #271
  Step 1: Install and test     PASSED
  Step 2: Build package       PASSED
  Step 3: Deployment          Not present in PR workflow
       │
       ▼
Source commit abc123 has matching CI status
```

**Do not use a green build on an old SHA as proof that a new commit passes.** When the source branch receives additional commits, read the CI status of the latest revision and ensure required steps actually ran.

### 5.2. A Pipeline Is a Process That Can Fail

A command in `script` may return a non-zero exit code; an image may fail to pull; dependencies may time out; a runner may be offline or run out of RAM. These cases cause the pipeline to fail or stop early, but **do not prove** there is a business logic bug. You must read the logs and distinguish between code errors, environment errors, flaky tests, or infrastructure errors.

### 5.3. An Event Does Not Equal Business Intent

A push to `feature/*` may trigger tests; a push to `main` may trigger a build; a tag `v1.2.3` may trigger packaging. However, **an emitted event** does not automatically mean a user is authorized to deploy to production or that a version has been approved for release.

## 6. Core Terminology in YAML

| Term | Role | Example |
| --- | --- | --- |
| **Pipeline** | List of steps and execution conditions | `pipelines.default` |
| **Step** | Unit of work with script, environment, and status | Run unit tests |
| **Stage** | Groups multiple steps into one phase | Test or Deploy |
| **Parallel** | Runs several steps concurrently | Unit tests and lint |
| **Image** | Docker image providing tools for the step container | `node:22` |
| **Script** | Shell commands executed inside the step | `npm ci`, `npm test` |
| **Service** | Auxiliary container supporting a step (in supported environments) | PostgreSQL, Docker daemon |
| **Cache** | Temporary data used to speed up subsequent builds | npm cache |
| **Artifact** | Output files saved for later steps or users | `dist/**`, test reports |
| **Pipe** | Packaged reusable integration task | Publish artifact, notifications |
| **Runner** | Infrastructure executing the step | Cloud Linux or self-hosted |
| **Deployment** | Step/stage marked as targeting an environment | `deployment: staging` |
| **Variable** | Value used at runtime | `BITBUCKET_COMMIT`, `API_URL` |

### 6.1. Step and Script Are Not the Same

A step can execute **multiple commands**:

```yaml
- step:
    name: Install and test
    script:
      - npm ci
      - npm test
      - npm run lint
```

These commands run in the same step environment in order. However, **the next step normally has its own environment**, so you should not assume the `node_modules/` directory or exported shell variables persist. To share files intentionally, use artifacts; to reuse dependencies across builds, use appropriate caches.

### 6.2. Pipeline Run Differs from Step and Stage

A pipeline run can consist of multiple steps, running sequentially or in parallel. The UI may display the run as `FAILED` even if only **one** test step fails. When troubleshooting, find the first step that caused the failure rather than looking only at the overall status color.

## 7. Choosing Start Conditions: default, branches, PR, tags, custom

This part determines **CI scope** and operational cost.

### 7.1. Standard Conditions

| YAML key | When does it typically run? | Suitable example |
| --- | --- | --- |
| `default` | Push to a branch not matching a branch-specific definition | Basic testing for all feature branches |
| `branches` | Push to a branch whose name matches a pattern | Builds on `main`, `develop`, `release/*` |
| `pull-requests` | PR created/updated per PR pipeline conditions | Validating changes under review |
| `tags` | Git tag matching a pattern | Packaging release candidates |
| `custom` | Run manually or on a configured schedule | On-demand smoke tests, maintenance tasks |
| `triggers` at root level | Conditional event rules, can trigger multiple named custom pipelines | Separating multiple independent workflows on the same event |

**Note on current Cloud version:** Beyond traditional selector definitions, Bitbucket Cloud also supports **`triggers`** at the root level with logical conditions. This model can allow **multiple pipelines to run in parallel for a single event**, whereas traditional selectors pick one pipeline per rule. `triggers` can be **additive** to selectors, so you must check for duplicates when applying them.

### 7.2. `default` and `branches`

Example:

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Test on other branches
        script:
          - npm ci
          - npm test

  branches:
    main:
      - step:
          name: Test and build main
          script:
            - npm ci
            - npm test
            - npm run build
```

In this example, a push to `main` selects the `branches.main` pipeline; branches without a specific definition run `default`. **It does not mean both default and branches.main always run for the same push** merely because both appear in the YAML.

### 7.3. `pull-requests` and Important Differences

A PR pipeline in Bitbucket Cloud is designed to test changes in the PR context:

- It can run when a PR is created/updated per product conditions.
- Includes a step **integrating the destination branch into the working branch** to test code mergeability. If merging fails during preparation, the PR pipeline may stop.
- Integration during the build **is not an actual Git merge onto the destination repository**; it does not change PR status to Merged.
- **PRs whose source is a forked repository do not automatically trigger pull-request pipelines**, per Atlassian documentation.
- A PR pipeline can run **at the same time** as a default/branch pipeline for the same commit if conditions overlap.

Example:

```yaml
pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify proposed change
          script:
            - echo "Checking a pull request"
            - echo "Source branch: $BITBUCKET_BRANCH"
            - echo "PR ID: $BITBUCKET_PR_ID"
```

In the `pull-requests` selector, patterns like `'**'` match the **source branch** under the traditional selector model; **do not** treat it as a direct way to select the destination `main`. If you need conditions by destination, look at PR variables, conditional `triggers` capabilities, or script checks depending on design. Never expose production secrets to steps running code from untrusted contributors.

### 7.4. `tags` and `custom`

```yaml
pipelines:
  tags:
    'v*':
      - step:
          name: Package a version tag
          script:
            - echo "Tag: $BITBUCKET_TAG"

  custom:
    smoke-check:
      - step:
          name: Manual smoke check
          script:
            - echo "Run an approved smoke check"
```

- `tags`: can build software packages according to approved tags.
- `custom`: does not automatically run on every push merely by being defined in YAML; authorized users can trigger it from the UI or set up a schedule.
- A **manual step** placed inside an automated pipeline generally cannot be used as the **first** step; to make an entire workflow start manually, use a `custom` pipeline.

### 7.5. Skipping CI on a Commit

Bitbucket supports commit-message markers such as `[skip ci]` or `[ci skip]` to skip push-triggered pipelines per documented behavior. Do not use this marker as a **security mechanism**: anyone with commit access can deliberately insert the marker, and not all trigger/workflow types behave identically.

If a PR into `main` must have a green build, a marker that avoids running CI must not be treated as safety evidence; merge checks must be configured to verify the right commit and status.

## 8. First YAML Example: Testing Connectivity Without an Application

On a new sandbox repository, you can start with a safe pipeline requiring no npm, database, or cloud credentials.

Create **`bitbucket-pipelines.yml`** at the **repository root**:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Hello Bitbucket Pipelines
        script:
          - echo "Pipelines is running"
          - echo "Repository: $BITBUCKET_REPO_SLUG"
          - echo "Commit: $BITBUCKET_COMMIT"
          - echo "Branch: $BITBUCKET_BRANCH"
          - uname -a
```

**Explanation:**

- `image: alpine:3.20`: uses a small Linux container containing a shell and basic utilities.
- `pipelines`: holds workflow definitions.
- `default`: executes under the default push condition for matching branches.
- `step`: an execution unit.
- `name`: display name in the UI.
- `script`: commands to be executed.
- `BITBUCKET_REPO_SLUG`, `BITBUCKET_COMMIT`, `BITBUCKET_BRANCH`: useful default variables for traceability.

**Expected result:** once the file is committed/pushed and Pipelines is properly enabled, Bitbucket creates a run whose logs contain the repository slug, commit SHA, and branch.

The example does not deploy, push code back to the repository, or require secrets. When ready to move to Node, Java, or Python, choose an image with the appropriate project toolchain.

## 9. Getting Started in the Bitbucket Cloud UI

### 9.1. Creating a Pipeline from the UI

1. Open the **sandbox repository** on Bitbucket Cloud.
2. Select **Pipelines** from the repository navigation bar.
3. Choose **Create your first pipeline** or the corresponding setup option.
4. Select a technology-appropriate template or **Start from scratch**.
5. Open the YAML editor and create/populate `bitbucket-pipelines.yml` at the root.
6. Review the changes, especially any commands that might call external systems.
7. Commit the file following the repository's branch/PR workflow; an appropriately authorized user must ensure Pipelines is enabled.
8. Open **Pipelines** to view the triggered run, status, and logs.
9. If no run appears, check start conditions, filename, YAML validity, permissions, and Pipelines status.

The UI and template list may be updated by Atlassian; the **Configure your first pipeline** documentation is the reference for the current UI flow.

### 9.2. Creating via Local Git

An alternative on a cloned sandbox repository:

```bash
git status
git branch --show-current
git remote -v

# Open your editor and create bitbucket-pipelines.yml at the repo root.
git add bitbucket-pipelines.yml
git diff --cached --check
git commit -m "ci: add first Bitbucket pipeline"
git push origin HEAD
```

`git push origin HEAD` pushes commits from the current branch to the corresponding remote ref when Git is configured appropriately; before executing, verify the right branch and remote. For protected branches, open a PR rather than trying to bypass branch restrictions to add YAML.

### 9.3. Inspecting a Run

Once the pipeline has run, examine:

- Pipeline name and **source commit SHA**.
- Trigger cause: push, PR, tag, manual, or corresponding condition.
- Run status: pending/in progress/success/failed/stopped per the UI.
- Start/end times, steps, and the first failed step.
- Command logs; avoid accidentally copying secrets into tickets or public chats.
- Artifacts and test reports if generated by the pipeline.
- Links from the Commit or PR to the build status.

A `PASSED` run only confirms that **the steps executed under the current configuration** reported no errors; it does not prove that all necessary checks have been fully **defined**.

## 10. Practical CI Example for a Node.js Repository

Suppose `payment-api` has:

```text
payment-api/
├── package.json
├── package-lock.json
├── src/
├── test/
└── bitbucket-pipelines.yml
```

`package.json` contains `test`, `lint`, and `build` scripts. If an actual project uses Java/Gradle, Python/pytest, or Go, replace the commands and image accordingly.

### 10.1. A YAML Containing Branch CI and PR CI

```yaml
image: node:22

definitions:
  caches:
    npm: ~/.npm

pipelines:
  default:
    - step:
        name: Basic tests for other branches
        caches:
          - npm
        script:
          - npm ci --cache ~/.npm --prefer-offline
          - npm test

  branches:
    main:
      - step:
          name: Verify main
          caches:
            - npm
          script:
            - npm ci --cache ~/.npm --prefer-offline
            - npm run lint
            - npm test
            - npm run build
          artifacts:
            - dist/**

  pull-requests:
    '**':
      - step:
          name: Review validation
          caches:
            - npm
          script:
            - npm ci --cache ~/.npm --prefer-offline
            - npm run lint
            - npm test

  custom:
    training-staging-check:
      - step:
          name: Staging placeholder
          deployment: staging
          script:
            - echo "Example only - no real deployment"
```

### 10.2. How to Read the Example

- **Default**: tests branches without a dedicated `branches` definition, such as `feature/...`.
- **`branches.main`**: runs lint, test, and build when `main` receives a push.
- **`pull-requests.'**'`**: runs PR checks by source branch, including destination integration context when supported by the product.
- **`custom.training-staging-check`**: a pipeline that can be invoked manually; the step is tagged with the `staging` environment but **only echoes**, performing no actual deployment.
- **`definitions.caches.npm`**: stores the npm cache to reduce unnecessary package downloads; `npm ci` still installs dependencies from the lockfile.
- **`artifacts: dist/**`**: makes build output available for subsequent steps or artifact viewing per retention policies.

**Note on duplicate runs:** Pushing to a branch that already has an open PR can trigger both **default** and **pull-requests** for the same commit. If the goal is only to run PR tests, consider adjusting selectors to prevent overlap or using the newer controlled `triggers` conditions. Do not assume Bitbucket is broken just because the UI displays two pipeline runs.

### 10.3. Why Use a Lockfile and a Specific Image?

`npm ci` relies on `package-lock.json`, providing more consistent dependency installation. `image: node:22` selects a runtime with an explicit major version instead of `latest`; for critical systems, you can pin Docker images by digest and verify image provenance.

Do not use untrusted images or scripts that download and execute arbitrary code from the Internet without verifying provenance, especially if the pipeline has access to secrets or deployment permissions.

## 11. Execution Environments: Cloud-Hosted vs. Self-Hosted Runners

### 11.1. Cloud-Hosted Pipelines

In the default model, Bitbucket provisions execution environments on Atlassian infrastructure. Most typical Cloud-hosted steps run inside **Linux Docker containers**, with the image and configuration defined by YAML.

**Advantages:** no build machines to operate, easy to get started, logs and statuses integrated with the repository.

**Limitations:** resources limited by size/plan, build duration limits, networking, and access to internal systems. Do not assume a cloud container can directly access a database or host inside an organization's private VPC.

### 11.2. Self-Hosted Runners

Bitbucket Cloud supports self-deploying runners to execute jobs on organization-managed infrastructure, including **Linux Docker**, **Linux Shell**, **Windows**, and **macOS** types according to published platform requirements.

| Model | Where it runs | When suitable | Additional responsibilities |
| --- | --- | --- | --- |
| Cloud-hosted Linux Docker | Bitbucket Cloud infrastructure | General CI, no internal resources needed | Controlling minute usage/images/secrets |
| Self-hosted Linux Docker | Organization-managed Linux host | Builds needing internal network, custom resources | Runner patching, Docker, networking, access |
| Self-hosted Linux Shell | Directly on Linux host | Toolchains/devices or shell-suited flows | Weaker isolation than containers unless custom-designed |
| Self-hosted Windows | Windows host | .NET/Windows-specific builds | OS maintenance, PowerShell, credentials |
| Self-hosted macOS | Mac host | Apple ecosystem builds | Corresponding infrastructure and licensing |

Do not assume a step will use Windows or macOS merely by specifying a Windows/macOS Docker image on a Cloud runner. You need the **appropriate runner type**, labels, and supported product conditions.

### 11.3. Self-Hosted Does Not Mean Safer

A self-hosted runner can access internal resources, which makes it **even more dangerous if untrusted PR code** runs alongside sensitive credentials. You must isolate runners by trust level, protect tokens, restrict outbound network traffic, purge stale state, and monitor hosts.

Atlassian states that **self-hosted runner build minutes do not count against hosted build minutes**, though the organization pays for compute, storage, networking, and operations. Other limits/concurrency must still be checked against plan and configuration.

### 11.4. Pipeline Orchestrates, Runner Executes

```text
Bitbucket Cloud:
  - receives event
  - reads YAML
  - schedules job
  - tracks status
  - displays logs/results
            │
            ├── Cloud-hosted Linux Docker
            │
            └── Self-hosted runner
                   ├── Linux Docker/Shell
                   ├── Windows
                   └── macOS
```

This distinction helps when troubleshooting: a **Pending** pipeline may result from a lack of online runners rather than a code logic error.

## 12. Step Isolation, Caches, Artifacts, and Services

### 12.1. Why Does the Next Step Not See Newly Created Files?

Each step normally has an independent working environment. For example, a Build step generates `dist/app.js`, yet a Deploy step in a new environment may not see that file unless an **artifact** is published.

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Build
        script:
          - npm ci
          - npm run build
        artifacts:
          - dist/**

    - step:
        name: Inspect packaged output
        script:
          - ls -la dist
```

**Explanation:** `artifacts` preserves output via Pipelines mechanisms so subsequent steps can retrieve it. Artifacts do not replace an **artifact registry** for long-term version storage. Atlassian currently states artifacts typically expire after **14 days**; push important packages/images to a separately governed repository.

### 12.2. Cache vs. Artifact

| Component | Purpose | Example | Note |
| --- | --- | --- | --- |
| **Cache** | Speeds up dependency installation across runs/steps | npm cache | Do not use as proof that output was tested |
| **Artifact** | Shares/saves output from a step | `dist/**`, coverage reports | Subject to lifecycle/storage limits |
| **Service** | Runs temporary dependencies for a step | Database or Docker daemon | Requires resources and port/network configuration |
| **Container image** | Selects an environment with needed tools | `node:22` | Needs version pinning and trusted source |

Do not store secrets in artifacts or caches. Scrub sensitive data and define specific file patterns to avoid publishing `.env`, cloud credentials, or private keys.

### 12.3. Parallel Steps Speed Up Execution but Consume Resources

Lint and unit tests can run in parallel when independent:

```yaml
image: node:22

pipelines:
  default:
    - parallel:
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
```

This reduces wait time in some cases, but can increase **total resource consumption** and is subject to concurrency limits. Do not assume artifacts produced by one parallel step are always available to **another parallel step** running concurrently.

### 12.4. Services Need a Clear Purpose

Integration tests may need a database, Redis, or a Docker daemon. When adding a service, you must:

- Select an appropriate image and version.
- Configure non-sensitive variables, endpoints, and readiness checks.
- Account for memory/resources of both the step and the service.
- Never expose production data into the build environment.
- Distinguish temporary test containers from real deployment infrastructure.

## 13. Bitbucket Pipelines in Pull Requests and Merge Checks

### 13.1. Build Status Is a Signal, Not Approval

A pipeline reporting `SUCCESSFUL` means **the commands in the definition executed without returning errors**. Reviewers must still verify:

- Does the PR meet business requirements?
- Does the diff introduce untested security/architectural changes?
- Is the result attached to the current **HEAD commit** or an old SHA?
- Did the build run in the right branch/destination context?
- Were tests skipped or run only against mocks?
- Are there findings from Code Insights or third-party scanners requiring explanation?

### 13.2. Combining with Merge Checks

A typical governance configuration includes:

```text
Developer pushes feature branch
        │
        ▼
Pipelines runs tests on commit/PR
        │
        ▼
Build status attached to commit
        │
        ▼
Reviewer reads Diff + Logs + Reports
        │
        ▼
Merge checks evaluate:
  - approvals
  - unresolved tasks
  - successful builds on the latest commit
  - other conditions per policy
        │
        ▼
Authorized user performs merge
```

If you need to **enforce** a green build before merging, the repository/project must configure **merge checks** and verify **enforcement** capabilities by plan. In Bitbucket Cloud, many checks on non-Premium plans may only warn; **Premium** enables enforcing configured checks. You must also restrict direct pushes to protected branches so there is no bypass around the PR workflow.

### 13.3. Code Insights Is Not Build Status

A security scanner may produce a **Code Insights FAILED** report while the CI step still exits with `0` and the build status reports green. Code Insights results do not automatically become mandatory merge checks.

If a team wants scanner failures to **block merges**, they must design a CI status or Forge custom merge check per policy along with enforcement settings. **Pipelines** provides the place to run the scanner; **Code Insights** presents findings; **merge checks** decide blocking conditions; **reviewers** evaluate context.

### 13.4. Watch Out for PRs from Forks

Per **Pipeline start conditions** documentation, pull-request pipelines **do not automatically trigger from PRs whose source is a forked repository**. You need a separate CI plan, such as running on the fork's branch when permitted, or controlled builds triggered by a maintainer.

Never grant production secrets to a fork or run untrusted code on internal runners just to get a green build badge on a PR. Testing designs for external contributions must prioritize credential safety over convenience.

## 14. Delivery and Deployment Environments: From Build to Release

### 14.1. Distinguishing Continuous Delivery from Actual Deployment

A pipeline can **build an artifact** without deploying. A deploy step executes commands impacting a specific environment. These two responsibilities must be separated clearly:

| Phase | Output | Typical Permissions Needed |
| --- | --- | --- |
| Verify | Test/lint/scan results | Read repository and required dependencies |
| Package | Versioned artifact/image | Write to registry/artifact store |
| Deploy staging | Service updated in staging environment | Scoped staging credentials |
| Deploy production | Production service updated | Production credentials + approval/policy |
| Verify/rollback | Health checks, rollback if needed | Operational permissions per runbook |

Do not allow arbitrary branches or contributors to trigger production deployments.

### 14.2. Marking a Deployment Step

```yaml
image: alpine:3.20

pipelines:
  custom:
    staging-check:
      - step:
          name: Staging integration placeholder
          deployment: staging
          script:
            - echo "Confirm staging configuration"
            - echo "No actual deployment is performed"
```

The `deployment: staging` keyword tells Bitbucket the step is linked to the staging environment for tracking/displaying deployment info and environment-scoped variables. **It does not inherently contain deployment commands**: the example script only echoes.

When building real CD, you need dedicated release commands, permission controls, post-checks, and rollback. Atlassian provides a **Deployments dashboard**, deployment variables, and, depending on plan/permissions, **deployment permissions**.

### 14.3. Manual Steps and Approvals

A production deployment step may require an authorized user to trigger it. However:

- Manually triggering a `custom` pipeline **is not in itself a security approval**.
- `trigger: manual` on a step has placement and ordering restrictions; the first step of an automated pipeline cannot be configured as manual in the basic model.
- Environment permissions can block unauthorized users from triggering a deployment.
- Even when the UI permits execution, credentials must still be protected and the artifact/version being deployed must be verified.

Do not use an `echo "approved"` in a script as a substitute for an organization's approval workflow.

## 15. Secrets, Credentials, and OIDC

Pipelines often need credentials to read package registries or deploy. This is the highest-risk area if YAML, branches, and runners are left uncontrolled.

### 15.1. Scoped Environment Variables

Per **Variables and secrets** documentation, the precedence order when variable names collide is fundamentally:

```text
Pipeline variable > Deployment variable > Repository variable > Workspace variable
```

| Variable Type | Purpose | Example |
| --- | --- | --- |
| **Workspace variable** | Configuration shared across repositories | `ORG_PACKAGE_REGISTRY` |
| **Repository variable** | Value specific to one repository | `SERVICE_NAME` |
| **Deployment variable** | Value scoped to staging/production environments | `API_URL`, environment credentials |
| **Pipeline/custom variable** | Value provided when running a workflow | Version, valid feature flag |
| **Default variable** | Information provided by Bitbucket per run | `BITBUCKET_COMMIT`, `BITBUCKET_BRANCH` |

**Never commit tokens or private keys to `bitbucket-pipelines.yml`.** For sensitive data stored in Bitbucket, mark variables as **Secured** to mask values in the UI/logs per product mechanisms. Even with masking, never print secrets, pass them through debug commands, or place them in artifacts.

### 15.2. OIDC Reduces Reliance on Long-Lived Keys

Bitbucket Pipelines supports **OpenID Connect (OIDC)** so workloads can obtain short-lived identities/tokens and access services like AWS/GCP/Vault when appropriate trust policies are configured.

Example declaring intent:

```yaml
pipelines:
  custom:
    inspect-oidc:
      - step:
          name: OIDC test placeholder
          oidc: true
          script:
            - echo "OIDC identity is configured for this step"
            - echo "Never print the raw OIDC token"
```

You must configure a **trust policy on the resource server** matching the workspace/repository/environment—enabling `oidc: true` alone does not grant cloud permissions. Never print `$BITBUCKET_STEP_OIDC_TOKEN` to logs. For production, prefer short-lived tokens with least-privilege scoping over long-lived cloud keys stored as variables.

### 15.3. Risks with Untrusted PR Code

Any executed script command can attempt to read environment variables or make network calls. Be especially careful when:

- External contributors can modify executed code/scripts.
- Pipeline configuration is altered via unreviewed PRs.
- Runners have network reachability to internal systems.
- Build steps use SSH keys or tokens with repository write permissions.
- Dependency installation tools run post-install scripts.

Mitigations: separate runner trust zones, restrict secrets by environment, review YAML, do not grant deployment permissions to pipelines checking PRs from untrusted sources, and protect branches containing release configurations.

## 16. Limits, Build Minutes, and Costs

### 16.1. Limits by Plan and Runner Type

Atlassian's **Limitations of Bitbucket Pipelines** documentation currently lists varying **hosted build minutes per month** by plan. Reference tiers at the time of writing:

| Bitbucket Cloud Plan | Included Hosted Build Minutes/Month |
| --- | ---: |
| Free | 50 |
| Standard | 2,500 |
| Premium | 3,500 |

Figures and plans are subject to change by Atlassian; before budgeting, check the **Limitations** page, Billing, and actual workspace configuration. Build minute multipliers may depend on step size; not every wall-clock minute equals one billed build minute.

**Self-hosted runners:** Atlassian does not charge hosted build minutes for jobs run on self-managed infrastructure, though the organization bears compute, maintenance, power, network, storage, and security costs.

### 16.2. Technical Limits with Practical Impact

- Hosted Pipelines use resources, step sizes, and concurrency limited by plan.
- Pushes containing **too many refs** (e.g., more than five branches/tags/bookmarks per limits published by Atlassian) may not trigger pipelines like normal pushes.
- Pipelines currently primarily uses **IPv4** for networking per limitations documentation.
- Artifacts have retention periods; do not treat them as long-term release storage.
- Increasing parallel steps can reduce wait times but increases consumption.
- A job not running due to **quota**, **offline runner**, or **insufficient resources** should not be misclassified as a code error.

### 16.3. Reducing Duplicate Builds and Waste

Strategies:

1. Run heavy tests only when needed: choose the right branch, PR, tag, or condition.
2. Do not inadvertently define the same test suite in `default`, `pull-requests`, and `triggers` without expecting multiple runs.
3. Cache dependencies properly; do not cache secrets or outputs in place of testing.
4. Use parallelism while balancing duration against total resource consumption.
5. Avoid running deployments on every feature push.
6. Cancel or mark obsolete older builds per supported workflows when new commits arrive.
7. Monitor build minutes, failure rates, and runner queue wait times.

**Never optimize costs by disabling mandatory security checks** on production branches. Optimization must align with the organization's accepted risk level.

## 17. How Pipelines Integrates with Other Bitbucket Cloud Components

| Component | Integration Point with Pipelines | Responsibility Boundary |
| --- | --- | --- |
| **Git commits/branches** | Triggers runs, selects code by SHA/ref | Git stores code, does not test it automatically |
| **Pull requests** | Displays build status, logs, and can test PR context | Approvals/comments belong to review workflow |
| **Merge checks** | Evaluates successful builds and other criteria | Enforcement settings reside outside CI scripts |
| **Branch restrictions** | Protects branches holding YAML and target branches | Does not replace pipelines |
| **Deployments** | Tracks environments and deployment runs | Requires real deploy commands and environment permissions |
| **Code Insights** | Scanners/pipes can publish reports/annotations | `FAILED` report does not automatically act as a hard merge gate |
| **Pipes** | Packages external service integration tasks | Verify pipe version, publisher, and secrets |
| **Webhooks** | Triggers external CI systems or sends events | Internal Pipelines does not strictly require custom webhooks |
| **Self-hosted runner** | Executes steps in self-managed environments | Owners must secure runners/infrastructure |
| **Jira** | Can link builds/deployments to work items | Jira issues do not automatically satisfy CI pass conditions |

Having both Pipelines and Jenkins on one repository is not inherently wrong. However, you must define **which pipeline is the source of truth for merge checks**, preventing a green status from a secondary job from masking a failing security job.

## 18. Common Troubleshooting Procedures

| Symptom | Possible Cause | Check | Resolution |
| --- | --- | --- | --- |
| Push to branch produces no run | Pipelines not enabled, YAML wrong path, selector mismatch | Repository → Pipelines, root file, event | Enable feature, fix YAML/selector |
| YAML rejected | Bad indentation, wrong keys, invalid structure | YAML editor/validator and logs | Fix schema, do not alter unrelated files |
| `npm ci` fails | Missing lockfile or mismatch | `package-lock.json`, npm logs | Sync lockfile via proper process |
| `npm test` reports command not found | Image lacks toolchain or script | Image, package.json, npm logs | Select suitable image/tool |
| PR has two runs for the same commit | `default`/branch and `pull-requests` both match | Run reason, selectors | Design non-overlapping conditions |
| No PR pipeline from fork | Trigger limitation for forked sources | Source repository/PR type | Use safe fork CI workflow |
| Run `PENDING` too long | Quota/concurrency limit or runner offline | Workspace minutes, runner health | Adjust capacity/runner |
| Second step cannot find `dist/` | Artifacts not declared or wrong path | Step output and artifact config | Publish valid artifacts |
| Docker build fails | Missing Docker service or insufficient memory | Step services, Docker logs | Provision proper service/resources |
| Green build but PR cannot merge | Merge checks, approvals, tasks, branch permissions, or conflicts | PR checks/destination rules | Satisfy PR conditions, do not force merge |
| Green build on old SHA | Source branch received new commits | Run SHA and PR HEAD | Run/wait for CI on the new commit |
| Pipeline cannot reach internal server | Cloud runner is outside internal network | Network, firewall, DNS | Use controlled runner/network design |
| Deployment does not run | Manual approval, environment permissions, missing credentials | Deployment settings, logs | Fix permissions, do not bypass |
| Secret printed in logs | Debug script/third-party tool logs data | Logs, config, artifacts | Revoke/rotate secret and fix workflow |
| Too many build minutes used | Overlapping triggers, oversized steps, missing cache | Billing, run history | Optimize conditions and dependencies |
| Script returns exit 0 despite test failure | Error swallowed with `|| true`, exit code ignored | Shell script, test logs | Fix script so failures are surfaced |
| Release tag fails to trigger | Tag pattern mismatch or push ref limit | Tags selector and Git ref | Check event/actual tag |
| Merged pipeline did not deploy | No deployment step or manual gate not executed | YAML, Deployments | Execute approved release workflow |

### 18.1. Investigation Order

1. **Is there a valid event?** Which commit/PR/tag/ref? What SHA?
2. **Does the YAML on that branch have a matching pipeline?** Are triggers configured?
3. **Is Pipelines enabled?** What are workspace minutes and runner status?
4. **Was a run created?** Is the status `PENDING`, `IN PROGRESS`, `FAILED`, or `SUCCESSFUL`?
5. **Which step failed first?** Image, script, dependency, service, permission, or network?
6. **Is the data fresh?** Are logs, artifacts, and build status tied to the right SHA?
7. **Does the PR have other conditions?** Reviewers, tasks, merge checks, or branch restrictions?
8. **Were there recent config changes?** YAML, image tag, lockfile, credentials, runner?

When logging an incident ticket, provide the **pipeline URL, run ID, commit SHA, step, failing command, and non-sensitive messages**—never paste tokens or full environment dumps.

## 19. End-to-End Scenario: Payment API from Commit to Release

The `commerce-team` develops `payment-api`, using `feature/*`, `main`, and `release/*`.

### 19.1. Business Requirements

- Developers work on feature branches and open PRs into `main`.
- Before review, lint and unit tests are required.
- After merging into `main`, building the artifact is required.
- For release, the release manager actively triggers the staging workflow and reviews tests.
- Production deployment must never execute automatically just because someone pushed to a feature branch.
- A PR with a critical security finding must not be considered safe merely because unit tests pass.

### 19.2. Choosing Workflows by Scope

| Event | Pipeline That Should Run | Output |
| --- | --- | --- |
| Push to feature branch without a PR | Basic CI (`default`) | Test status |
| PR from a branch in the same repo opened/updated | `pull-requests` | PR test/analysis status |
| Push/merge to `main` | `branches.main` | Tests + build artifact |
| Create release tag `v*` | `tags` if used by the organization | Versioned package/image |
| Start staging release | `custom` or controlled deployment step | Deployment record and smoke tests |
| Production deployment needed | Approved workflow with environment permissions | Release from approved artifact/SHA |

### 19.3. How a PR Is Verified

```text
PR #42: feature/payment-timeout → main
Source HEAD: abc123

Pipelines:
  PR validation: SUCCESSFUL (abc123)
Review:
  1 approval, 1 unresolved task
Security:
  HIGH finding under triage

Conclusion: Do not merge immediately just because CI is green.
```

Reviewers must resolve tasks, evaluate findings, and comply with policy. If a developer subsequently pushes commit `def456`, you must check the run/status on **`def456`**; `abc123` is no longer sufficient evidence for the new code.

### 19.4. When Is a Self-Hosted Runner Needed?

For example, payment integration tests must connect to a mock service inside the corporate network. Cloud-hosted runners may lack a route. The team can use a dedicated self-hosted runner for this test, provided they:

- Never run untrusted PR code alongside production secrets.
- Allow only minimal required network access.
- Separate test data from real payment data.
- Configure runner access, logging, images/toolchains, and patching.
- Verify build statuses still link to the commit/PR.

## 20. Hands-On Exercises

### Exercise A — Create a First Dependency-Free Pipeline

On a sandbox repository:

1. Enable Bitbucket Pipelines per your granted permissions.
2. Create `bitbucket-pipelines.yml` from the `alpine:3.20` example in Section 8.
3. Commit to a test branch and push.
4. Open **Pipelines** and select the corresponding run.
5. Record the step name, commit SHA, status, and one log line.
6. Edit an `echo` line, create a new commit, and verify a new run starts if the selector matches.
7. Explain why the YAML file must reside at the **repository root**.

### Exercise B — Distinguishing Selectors

Given the definitions:

```yaml
pipelines:
  default:
    - step:
        script:
          - echo "default"
  branches:
    main:
      - step:
          script:
            - echo "main"
  pull-requests:
    '**':
      - step:
          script:
            - echo "pr"
```

Predict:

| Action | Expected Outcome |
| --- | --- |
| Push `feature/login` branch without a PR | `default` |
| Push `main` branch | `branches.main` |
| Push `feature/login` with an existing same-repo PR | May run both **default and PR pipeline** |
| PR sourced from a fork in another repository | Does not automatically trigger `pull-requests` pipeline per documented flow |
| Run a job on administrative request | Requires a `custom` definition or other suitable mechanism |

Explain why running two pipelines is not necessarily a bug, though build minutes must be considered.

### Exercise C — Drawing the Boundary Between CI and Merge Policy

Suppose a PR has:

```text
Source HEAD: 123abc
Pipeline: SUCCESSFUL
Reviewer approvals: 0
Unresolved tasks: 2
Branch destination: main
```

Answer:

1. What does Pipelines prove?
2. Why does a green pipeline not automatically guarantee the PR is mergeable?
3. Which merge checks must be configured if the team wants to block merging without review?
4. When is enforcement mandatory by plan?
5. If developers have direct Write access to `main`, are there risks outside PRs?

### Exercise D — Optimization and Security

A repo runs identical unit tests in `default`, `pull-requests`, and `triggers` on push. A step containing a production secured variable also runs on feature branches. Propose how to:

- Minimize selectors, eliminating runs that add no extra evidence.
- Grant secrets only to appropriate deployment environments.
- Evaluate untrusted PR code and runner choices.
- Separate unit tests, security scans, builds, staging, and production.
- Determine which single build/status merge checks should inspect.
- Document how to verify build minute savings without reducing safety.

### Exercise E — Reading Pipeline Failures

A run has three steps:

```text
Step 1: Install dependencies   PASSED
Step 2: Unit tests             FAILED
Step 3: Package                NOT RUN
```

Locate the failing test command and exit code in the logs, verify the commit SHA, investigate differences between local and CI, fix the code or test legitimately, and push a new commit. Do not modify YAML to `npm test || true` to fake a green pipeline.

## 21. Self-Assessment Questions

1. What role does Bitbucket Pipelines play in CI/CD on Bitbucket Cloud?
2. What is the required filename and location of the configuration file?
3. Is pipeline definition scope tied primarily to the repository or the workspace?
4. How do pipeline, step, stage, and runner differ?
5. How does `default` differ from `branches.main`?
6. How does a pull request pipeline test destination branch context?
7. Why can a push on a branch with a PR create two runs?
8. Do PRs from forks automatically trigger pull-request pipelines like same-repo PRs?
9. What distinct needs do `tags` and `custom` serve?
10. How do the new conditional `triggers` differ from traditional selectors?
11. Why is `image: node:22` not suitable for every project?
12. How do caches differ from artifacts?
13. Why does the second step normally not see files created by the previous step?
14. When is a self-hosted runner needed, and who is responsible for securing it?
15. Does a green build mean all security checks were performed?
16. Does a `FAILED` Code Insights report automatically block merges on Cloud?
17. What mechanisms must be combined to require a green build before merging?
18. Why must build status be checked against the source HEAD SHA?
19. Does `deployment: staging` automatically execute deployment commands?
20. Why should production secrets not be available in PR pipelines?
21. Do secured variables guarantee secrets cannot be leaked under any circumstances?
22. How does OIDC reduce the need to store long-lived credentials?
23. How do hosted build minutes differ from self-hosted runner costs?
24. What should you do when a pipeline stays Pending for a long time without source changes?
25. If a job fails due to network/runner issues, can you conclude the code is broken?

**Completion criteria:** The learner describes Pipelines as an integrated Bitbucket Cloud CI/CD service, creates and reads a basic run, selects appropriate events/refs to test, distinguishes build evidence from merge decisions, and recognizes limits regarding cost, runners, permissions, and security.

## 22. Team Basic Pipeline Design Checklist

### Before Writing YAML

- [ ] Identify whether the goal is verify, package, or deploy.
- [ ] Specify the repository, branch/PR/tag, and triggering events.
- [ ] Distinguish mandatory CI from manually triggered tasks.
- [ ] Select trusted images/toolchains with appropriate versions.
- [ ] List required dependencies, services, and resources.
- [ ] Identify which build status this pipeline will produce for PRs.
- [ ] Define clear failure criteria (test exit codes, security thresholds).

### During Implementation

- [ ] `bitbucket-pipelines.yml` is at the root and reviewed like code.
- [ ] Start conditions do not inadvertently overlap.
- [ ] Secrets are absent from YAML and artifacts.
- [ ] Branch restrictions protect `main` and the YAML review process.
- [ ] Production deploy credentials are not granted to untrusted PR steps.
- [ ] Artifact/cache paths are specific and contain no sensitive data.
- [ ] Runners/environments are chosen based on trust and networking.
- [ ] Time/resource limits and a build-minute usage plan are in place.

### During Observation and Maintenance

- [ ] Verify the commit SHA and trigger cause of each run.
- [ ] Read the first failed step and actual error without masking via exit code 0.
- [ ] Monitor duplicate runs and quotas.
- [ ] Match build status against the PR HEAD before reviewing.
- [ ] Combine merge checks and branch permissions per policy.
- [ ] Have a rerun path and controlled handling for flaky tests.
- [ ] Periodically review image versions, dependencies, tokens, and runner patches.
- [ ] Verify deployment permissions and rollback procedures prior to release.

## 23. Official References

The documentation below is for **Bitbucket Cloud**; do not substitute Bitbucket Data Center guides:

- [Get started with Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Configure your first pipeline — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/)
- [Configure bitbucket-pipelines.yml — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-bitbucket-pipelinesyml/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Docker image options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/docker-image-options/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Runners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Configure a runner in bitbucket-pipelines.yml — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/)
- [Limitations of Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/)
- [Set up and monitor deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Deployment permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Integrate Pipelines with resource servers using OIDC — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pipeline start conditions for pull requests and forks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Code Insights — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/)

**Remember:** **Bitbucket Pipelines** is where CI/CD tied to a Bitbucket Cloud repository is defined and executed. `bitbucket-pipelines.yml` states **when to run, where to run, and what commands to execute**; build statuses/logs are **evidence**, not approvals or merge permissions. To use it safely in a team, control **event scope, runner resources, secrets, build minutes, test quality, and independent merge checks/branch permissions** before automating releases.
