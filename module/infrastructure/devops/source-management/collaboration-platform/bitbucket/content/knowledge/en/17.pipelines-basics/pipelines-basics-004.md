# Configuring Default Pipelines and Branch or Tag Pipelines in Bitbucket Cloud

In a Git repository, a team may want to **run unit tests on every branch**, **run a full build when `main` is updated**, **verify releases on `release/*`**, and **package when a tag `v1.2.0` is pushed**. Bitbucket Pipelines solves this with the `bitbucket-pipelines.yml` file in the repository using three core selectors: **`default`**, **`branches`**, and **`tags`**.

This lesson belongs to the **Pipelines Basics** chapter of the **COLLABORATION_BITBUCKET** module. When a team collaborates through workspaces, Git repositories, permissions, branches, pull requests (PRs), and code reviews, automated pipelines provide testing evidence before merging. Some workflows also use webhooks, runners, and security tools. This lesson focuses on **selecting the right pipeline when pushing a branch or tag**, understanding job scope, and checking results—not writing a complete production deployment pipeline.

> **Scope:** Examples use **Bitbucket Cloud**. Node.js/npm commands, branch names, repositories, and tags are illustrative; apply them only when the actual repository contains `package.json`, `package-lock.json`, and matching scripts. UI, service plans, and resource limits are subject to change. Never use production credentials or branches for experimentation.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Place `bitbucket-pipelines.yml` in the right location and explain `image`, `pipelines`, `step`, and `script`.
2. Distinguish the **`default`** pipeline from dedicated rules under **`branches`** and **`tags`**.
3. Write YAML with distinct pipelines for `main`, `develop`, `feature/*`, `release/**`, and tags `v*`.
4. Predict which pipeline will run when pushing to a branch or pushing a Git tag.
5. Understand `*` and `**` wildcards, exact branch names, and precedence for matching the most specific pattern.
6. Use **YAML anchors** to reuse steps without duplicating scripts repeatedly.
7. Inspect results in Bitbucket, distinguishing branch pipelines, tag pipelines, and PR pipelines.
8. Avoid unintended duplicate checks, incorrect patterns, misusing secrets, and uncontrolled automatic deployments.

## 2. How Bitbucket Pipelines Operates

**Bitbucket Pipelines** is the integrated CI/CD service in Bitbucket Cloud. Once enabled and configured, it reads the YAML file in the repository to determine **when to run**, **in which environment to run**, and **what commands to execute**.

```mermaid
flowchart TD
    A["Git push branch or tag"] --> B["Bitbucket reads bitbucket-pipelines.yml of the ref/commit"]
    B --> C{"Which event?"}
    C -->|"Branch push"| D{"Matching branches rule?"}
    D -->|"Yes"| E["Run selected branches pipeline"]
    D -->|"No"| F{"Is pipelines.default defined?"}
    F -->|"Yes"| G["Run default"]
    F -->|"No"| H["No matching automatic pipeline"]
    C -->|"Tag push"| I{"Matching tags rule?"}
    I -->|"Yes"| J["Run selected tags pipeline"]
    I -->|"No"| H
    E --> K["Docker container / runner: steps"]
    G --> K
    J --> K
    K --> L["Build status, logs, and test results"]
    L --> M["Reviewer checks PR / merge checks"]
```

The diagram only illustrates the **traditional `default` / `branches` / `tags` selectors**. Bitbucket Cloud also has `pull-requests`, `custom`, schedules, and advanced `triggers`; those mechanisms can add additional runs and are distinguished in a later section.

### Concepts to Remember

| Term | Meaning |
| --- | --- |
| **Pipeline** | A CI/CD execution run under a specific configuration for a commit/ref. |
| **Step** | Unit executing `script` commands in its own environment; sequential steps run in declared order unless configured in parallel. |
| **Image** | Container image providing tools/runtime, e.g., `node:22`. |
| **Branch** | Git reference that moves with new commits, e.g., `feature/SHOP-214`. |
| **Tag** | Git reference attached to a specific version/commit, e.g., `v1.2.0`. |
| **Build status** | Run result status displayed by Bitbucket and usable in merge checks. |
| **Runner** | Organization-managed execution environment option; does not change the semantics of `default`, `branches`, or `tags`. |

**Note:** Each step normally uses a separate container. Files created in an earlier step do **not automatically** exist in later steps unless artifacts or suitable storage mechanisms are used. Caches speed up dependencies, not prove a build passed.

## 3. Preparing the Repository and Enabling Pipelines

To follow along on a sandbox repository, you need:

- Read access to the repository; **Write** permission on the working branch to commit `bitbucket-pipelines.yml`.
- A repository belonging to a Bitbucket Cloud workspace allowed to use Pipelines under current plan/settings.
- Knowledge of the **actual integration branch** (`main`, `develop`, or another name); do not guess from examples.
- A **build/test command set that works locally** and a CI environment with necessary dependencies.
- Permission to view the Pipelines page, logs, and test results; enabling Pipelines or configuring variables may require administrative rights.

### Initializing the Configuration

1. Open the repository on Bitbucket Cloud.
2. Select **Pipelines**; if not enabled, run **Enable Pipelines** per your UI and granted permissions.
3. Choose a technology-appropriate template or manually create **`bitbucket-pipelines.yml`** at the **repository root**.
4. Verify the YAML on a test branch and create a PR per the team's branch restrictions.
5. Push the commit containing YAML so Bitbucket can read the config and trigger the corresponding run.

Correct path:

```text
orders-api/
├── bitbucket-pipelines.yml   # Exact filename at root
├── package.json
├── package-lock.json
└── src/
```

If you place the file at `ci/bitbucket-pipelines.yml`, misspell the filename, or only save it **locally without pushing**, Bitbucket will not use it as the standard root configuration shown in examples.

## 4. Starting with the Default Pipeline

`pipelines.default` defines an automatic **fallback pipeline for branches that do not match a specific rule in `pipelines.branches`**.

Minimal example for a Node.js project with `npm test`:

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Run unit tests
        script:
          - npm ci
          - npm test
```

Explanation:

- `image: node:22` requests a Docker environment with Node.js 22; in real repositories pick a supported version and consider pinning the image digest for high reproducibility.
- `pipelines:` is the root of execution route definitions.
- `default:` holds the step list for **branch pushes without a dedicated configuration**.
- `- step:` is an execution unit; `name` is the UI label.
- `script` contains shell commands run inside the container; a failing command (non-zero exit code) normally fails the step unless masked by the script.
- `npm ci` relies on `package-lock.json`; it fails if the lockfile is missing or inconsistent.

With this file, pushing to `feature/login`, `main`, or `develop` **all run default** because no branch-specific rule has been declared yet.

**Common misconception:** `default` **does not mean "pipeline that only runs on Git's default branch"**. `default` in YAML is a **fallback** for branches not matching specific configurations, distinct from a default branch named `main`.

## 5. Creating a Dedicated Pipeline for One Branch

When you need a different rule for `main`, add `pipelines.branches`:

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
          name: Test and build on main
          script:
            - npm ci
            - npm test
            - npm run build
```

When pushing:

| Pushed Branch | Selected Pipeline | Why |
| --- | --- | --- |
| `main` | `branches.main` | Exact branch name rule exists. |
| `develop` | `default` | No `develop` rule exists. |
| `feature/SHOP-214` | `default` | No `feature/*` rule exists. |
| `release/1.2` | `default` | No `release/*` rule exists. |

**Both default and branches do not run simultaneously for the same branch push** just because both blocks exist. Under traditional selectors, when `branches.main` matches, **default is not an additional pipeline for main**. If you want every branch to run tests, remember to include tests **in each specific rule** or use reusable steps.

### The Repository's Default Branch Is Not Necessarily main

If a repository uses `master`, `trunk`, or `production`, the `main:` rule will only match a branch **literally named `main`**, not automatically follow the "default branch" setting. Use the exact actual name and casing.

## 6. Using Glob Patterns for Branch Groups

`branches` and `tags` support **glob patterns** to select multiple reference names.

| Pattern | Matches | Does Not Match | Notes |
| --- | --- | --- | --- |
| `main` | `main` | `Main`, `develop` | Matching is case-sensitive. |
| `'feature/*'` | `feature/SHOP-214` | `feature/SHOP-214/ui` | `*` does not match `/`. |
| `'feature/**'` | `feature/SHOP-214`, `feature/SHOP-214/ui` | `fix/SHOP-214` | `**` can match across multiple path levels. |
| `'release/*'` | `release/1.2` | `release/1.2/rc1` | Suitable for single-level branch conventions. |
| `'release/**'` | `release/1.2`, `release/1.2/rc1` | `hotfix/1.2` | Covers nested branches if the team allows them. |
| `'v*'` | Tag `v1.2.0`, `v2.0.0-rc1` | Tag `release/1.2.0` | Tag patterns also follow glob rules. |
| `'**'` | Any branch/tag name within the block scope | — | Very broad; must be wrapped in quotes. |

### YAML Writing Rules

- **Wrap in single quotes** any pattern starting with `*`, e.g., `'**'`, because `*` has special meaning for YAML aliases.
- You may quote all patterns for clarity, e.g., `'feature/*'`, `'v*'`.
- Use **spaces for indentation**, never tabs.
- Branches and tags are **case-sensitive**: `'Release/*'` differs from `'release/*'`.
- Do not confuse **glob** syntax with **regex**: `feature/*` does not mean "arbitrary regular expression".

### What If Multiple Patterns Match?

In **traditional** selectors (`branches`, `tags`), Bitbucket selects **the most specific matching rule**, rather than running every matching rule sequentially. Example:

```yaml
pipelines:
  branches:
    'feature/*':
      - step:
          script:
            - echo "Generic feature"
    'feature/SHOP-214':
      - step:
          script:
            - echo "Specific feature"
```

When pushing `feature/SHOP-214`, the pipeline for the **specific name** is chosen instead of `feature/*`. Thus, avoid declaring overlapping patterns expecting scripts to **accumulate**. If two globs have unclear precedence, test with a specific branch name and consult Atlassian guidance.

## 7. Complete Configuration: default, branches, and tags

Suppose a team's Node.js project has:

- `npm test` to run unit tests;
- `npm run build` to produce a build;
- `package-lock.json` committed;
- branches `main`, `develop`, `feature/*`, `release/*`;
- version tags `v1.2.0`, `v1.3.0`...

Here is a **complete build/test-level YAML template**, without product deployment yet:

```yaml
image: node:22

definitions:
  caches:
    npm: ~/.npm
  steps:
    - step: &unit-test
        name: Unit tests
        caches:
          - npm
        script:
          - npm ci
          - npm test

    - step: &build
        name: Build application
        caches:
          - npm
        script:
          - npm ci
          - npm run build

pipelines:
  # Fallback for branches without a dedicated rule.
  default:
    - step: *unit-test

  branches:
    main:
      - step: *unit-test
      - step: *build

    develop:
      - step: *unit-test

    'feature/*':
      - step: *unit-test

    'release/**':
      - step: *unit-test
      - step: *build

  tags:
    'v*':
      - step: *unit-test
      - step: *build
```

### Reading the Template Top to Bottom

1. **`image`:** steps use the Node.js image unless overridden by a step.
2. **`definitions.caches.npm`:** declares the `~/.npm` cache to reduce re-downloading dependencies. Caches do not replace `npm ci`.
3. **`definitions.steps`:** defines two steps with **YAML anchors**: `&unit-test` and `&build`.
4. **`*unit-test`, `*build`:** aliases referencing the defined steps; each branch/tag avoids duplicating the full script.
5. **`default`:** for branches not matching rules in `branches`, e.g., `docs/update-readme`.
6. **`branches.main`:** runs tests **then** builds on `main`.
7. **`branches.develop` / `feature/*`:** runs unit tests only.
8. **`branches.'release/**'`:** runs tests + build on release branches, including multi-level nested names.
9. **`tags.'v*'`:** when pushing a version tag starting with `v`, runs tests + build against the commit referenced by the tag.

### Warnings About the Example

- `npm ci` and `npm test` must actually be runnable in the project. If the app needs a DB or service container, configure `services` and appropriate environment variables.
- `npm run build` only works if `package.json` defines a `build` script.
- Two steps run in separate containers. **Artifacts from the build step do not transfer automatically to a later step** if deployment is added later; `artifacts` or an artifact store is required.
- `image: node:22` illustrates a runtime version; pin images by tag/digest per team policy to avoid build drift.
- The example **does not automatically deploy** on tag push, as pushing a tag should never automatically grant production deployment authority.

## 8. Prediction Matrix When Pushing Branches/Tags

Applying the exact YAML from Section 7:

| Git Event | Matching Selector | Expected Steps |
| --- | --- | --- |
| Push `main` | `branches.main` | Unit tests → Build |
| Push `develop` | `branches.develop` | Unit tests |
| Push `feature/SHOP-214` | `branches.'feature/*'` | Unit tests |
| Push `feature/SHOP-214/ui` | **`default`** | Unit tests; because `feature/*` does not match an extra `/`. |
| Push `release/1.2` | `branches.'release/**'` | Unit tests → Build |
| Push `release/1.2/rc1` | `branches.'release/**'` | Unit tests → Build |
| Push `hotfix/urgent-login` | `default` | Unit tests |
| Push tag `v1.2.0` | `tags.'v*'` | Unit tests → Build |
| Push tag `v2.0.0-rc1` | `tags.'v*'` | Unit tests → Build |
| Push tag `release/1.2.0` | Does not match `tags.'v*'` | No matching **tag pipeline** in the template. |

**Important rule:** `default` is not a fallback pipeline for an unmatched **tag push**. It is a fallback for **branches** under traditional selectors. Never infer that a tag push ran tests merely because the corresponding branch once had a green pipeline.

A repository can generate multiple runs from **distinct events**, such as pushing a commit to `main` first and then pushing a tag onto that commit later; these are two independent Git events. Adding `pull-requests` or advanced `triggers` can introduce **additional** runs, discussed in Section 11.

## 9. Creating and Pushing a Branch to Test the Pipeline

Perform this only on a sandbox repository or a branch where you have Write permission. Use branch names matching the existing YAML:

```bash
git fetch origin
git switch main
git pull --ff-only origin main

# Create a test branch from a base branch permitted by the team.
git switch -c feature/SHOP-214-ci-config

# After adding or editing bitbucket-pipelines.yml:
git add bitbucket-pipelines.yml
git diff --cached -- bitbucket-pipelines.yml
git commit -m "ci: configure branch and tag pipelines"
git push -u origin feature/SHOP-214-ci-config
```

On the first push, inspect **Pipelines** on Bitbucket. Since branch `feature/SHOP-214-ci-config` matches `feature/*`, the configuration in the latest commit will run **Unit tests** per the sample YAML.

If the team requires PRs to modify `main`, open a PR from the test branch. Never push CI configuration directly to `main` when branch restrictions/merge checks prohibit it. Before merging, reviewers must check which scripts access secrets, networks, and external services.

### Running a Fallback Verification Test

On the sandbox, create branch `docs/check-default` and commit a harmless documentation edit. Because there is no rule for `docs/*`, the **default** pipeline will run. If you want **not to run CI on docs-only changes**, that requires advanced conditional design rather than expecting `default` to skip Markdown files automatically.

### Recording the Run

Record the branch name, commit SHA, expected selector, pipeline ID/status, step names, and timestamp. If the pipeline did not run, check exact branch casing, YAML file location, and Pipelines enabled status.

## 10. Creating a Tag and Testing the Tag Pipeline

A Git tag normally represents **a version or a release point**. A tag is not a branch; during a tag pipeline run, `BITBUCKET_TAG` may be populated while `BITBUCKET_BRANCH` is not necessarily set.

### Creating an Annotated Tag on a Verified Commit

```bash
# Inspect current commit; tag only after confirming this is the commit to version.
git rev-parse HEAD
git log -1 --oneline

# Example: version tag on the current sandbox commit.
git tag -a v1.2.0 -m "Release candidate v1.2.0"

# Push only the specific tag under test.
git push origin v1.2.0
```

When Bitbucket receives **tag push** `v1.2.0`, the `tags.'v*'` rule in the YAML **at the revision referenced by the tag** is evaluated to determine the pipeline. Ensure the tagged commit **already contains** the matching `tags` configuration; if the tag points to an older commit lacking YAML, do not expect the current YAML on `main` to be used automatically.

**Never run `git push --tags` unconditionally** in a real repository: it can push numerous unintended local tags. Never force-push, delete, or move release tags without a controlled process and team notification.

### Annotated Tags vs. Lightweight Tags

Bitbucket Pipelines can match `tags` rules for matching **Git tags**, not just branch names. Whether an organization uses lightweight or annotated tags should follow release conventions. Annotated tags store message/tagger metadata; having a tag alone **does not prove** the code was reviewed or the artifact qualifies for production.

### When a Tag Does Not Run

Check in sequence:

1. Was the tag **pushed to remote** or does it only exist locally?
2. Does the tag name match glob `'v*'`? `v1.2.0` differs from `V1.2.0`.
3. Does the commit pointed to by the tag contain `bitbucket-pipelines.yml` with a matching `tags` rule?
4. Is Pipelines enabled on the repository and within plan/quota capacity?
5. Does the **Pipelines** UI display a failed or pending run for that tag/commit?

## 11. Relationship with PR Pipelines and Other Trigger Mechanisms

When a team uses PRs and code reviews, distinguish the selectors:

| Selector | Typical Trigger | Relationship to `default` |
| --- | --- | --- |
| `default` | Push to a branch **not matching** `branches`. | Fallback pipeline for branches. |
| `branches` | Push to a branch matching name/pattern. | Replaces `default` on matching branches. |
| `tags` | Push tag matching name/pattern. | Independent of `default` meant for branches. |
| `pull-requests` | PR created/updated with source branch matching rule. | Can run **in addition to** branch/default pipelines → easily duplicates builds. |
| `custom` | Run manually or on configured schedule. | Does not run automatically merely on commit push under standard custom usage. |
| Advanced `triggers` | Event/expression-based conditions. | Can be **additive** with traditional selectors when both match. |

Example additional PR pipeline (do not include in the template unless needed):

```yaml
pipelines:
  pull-requests:
    '**':
      - step:
          name: PR checks
          script:
            - npm ci
            - npm test
```

For a PR with source branch `feature/SHOP-214`, when both `branches.'feature/*'` and `pull-requests.'**'` are configured, you may see **two separate runs** for a commit/PR. Clearly design one pipeline for branch checks and one for source–destination integration checks rather than running two identical jobs without purpose.

**Do not treat a PR pipeline as a tag pipeline.** A PR is tied to a source branch and runs checks in PR context; a tag pipeline is tied to the tagged commit and versioning rules. If the system uses advanced `triggers`, conditions can evaluate cumulatively; do not mistakenly assume traditional `branches/tags` "single pattern only" precedence applies to all new mechanisms.

## 12. Security and Release Controls by Branch/Tag

### Running CI Does Not Mean Permission to Deploy

YAML:

```yaml
pipelines:
  tags:
    'v*':
      - step:
          name: Verify release tag
          script:
            - echo "Validate release candidate"
```

only specifies **when to run** and **what commands to execute**. It does not require approvals, verify who is authorized to create tags, protect secrets, or establish merge checks.

To release safely:

- Protect **source/destination branches** with repository permissions and branch restrictions; require appropriate PRs/reviews/merge checks.
- Never allow tags created by users with inappropriate Write access to become an **automatic production deployment path** without additional control gates.
- Use **deployment environments**, deployment variables, and deployment permissions per service plan; for critical production branches, consider **manual steps**, authorized deployers, and internal approvals.
- When building artifacts by tag, record commit SHA, tag, and checksum/artifact ID so deployed versions are traceable.
- Self-hosted runners must still enforce secret protection and system permissions; a runner does not automatically make a pipeline "trusted".

### Example Separating Verification and Manual Deployment

The following merely describes an **additional** configuration for a tag pipeline after tests/builds complete; actual production execution requires separate scripts and policies:

```yaml
pipelines:
  tags:
    'v*':
      - step:
          name: Verify release source
          script:
            - echo "Verify commit and build results"
      - step:
          name: Approve production deployment
          trigger: manual
          deployment: production
          script:
            - echo "Demo only: no actual deployment"
```

This is a **manual step in YAML**, not the sole security approval. Depending on plan and setup, who can trigger the step/deployment also depends on **deployment permissions** and repository access controls. Never place production credentials into demo scripts or logs.

### Useful Environment Variables

| Variable | When Used | Notes |
| --- | --- | --- |
| `BITBUCKET_BRANCH` | Pipeline running in branch context. | Not guaranteed to have a value during tag pipelines. |
| `BITBUCKET_TAG` | Pipeline triggered by a tag. | Used to check version name, does not prove tag trustworthiness. |
| `BITBUCKET_COMMIT` | Every run tied to a Git commit. | Should be recorded in artifact metadata/logs. |
| `BITBUCKET_REPO_SLUG` | Identifies current repository. | Can change if repo is renamed; UUID is stabler for integrations. |
| `BITBUCKET_PIPELINE_UUID` | A single pipeline run. | Not a commit hash or tag. |

Safe inspection example without printing secrets:

```bash
printf 'commit=%s\nbranch=%s\ntag=%s\n' \
  "$BITBUCKET_COMMIT" "${BITBUCKET_BRANCH:-}" "${BITBUCKET_TAG:-}"
```

Custom variables for tokens/access keys should be placed in **Repository settings → Pipelines → Repository variables** or **deployment variables** with the **Secured** option enabled. Log masking has limitations; never print secrets to console, put them into artifacts, or send them to unauthorized endpoints.

## 13. Inspecting Results and Diagnosing When a Pipeline Does Not Run as Expected

### How to Inspect on Bitbucket Cloud

1. Open repository → **Pipelines**.
2. Select the run linked to the branch, tag, or commit you are checking.
3. Cross-check **ref**, **commit SHA**, **pipeline type**, and **timestamp**.
4. Open steps to read logs, status, and actual error codes.
5. If using a PR, inspect **build status**/merge checks on that PR; note PRs may also have reviewer, task, or merge permission conditions.
6. After changing YAML, inspect logs of the **new run**; a green result on an old commit does not prove the current config works.

### Common Errors Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| No pipeline runs after branch push. | Pipelines disabled, YAML not at root/uncommitted, branch has no rule and no default. | Verify settings, path, and the ref/commit containing YAML. |
| Pushed `main` but only see `default` tests. | YAML read by the run lacks `branches.main`, branch named differently, or config unmerged. | Verify Git ref, commit, and actual YAML content. |
| `feature/SHOP-214/ui` does not run `feature/*`. | `*` does not match nested slashes. | Use `'feature/**'` for multi-level paths or adjust branch naming convention. |
| YAML parse error near `*`. | Pattern starting with `*` is unquoted, or bad indentation. | Use `'**'`, `'v*'`, and indent with spaces. |
| Specific branch rule fails to run when general rule exists. | Specific rule overrides generic glob selection. | Check precedence; include required steps inside the specific rule. |
| Tag `v1.2.0` does not run. | Tag is local only, tagged commit lacks YAML/rule, tag name mismatch. | `git push origin v1.2.0`, verify tagged commit and `tags`. |
| Two builds appear for one PR. | Both branch/default and pull-requests pipelines run, or advanced trigger added. | Distinguish run types, design distinct check scopes or remove redundancy. |
| `npm ci` fails. | Missing lockfile, lockfile out of sync with `package.json`, incompatible runtime. | Inspect scripts, lockfile, and image. |
| `npm run build` reports Missing script. | Repo lacks a `build` script. | Use the project's actual build command. |
| Step 2 cannot find Step 1 output. | Each step uses a separate container; artifact not declared. | Declare and pass `artifacts` or store artifacts per workflow. |
| Build green despite failing tests in logs. | Script masks exit status using `|| true` or skips tests. | Ensure critical commands return non-zero exit codes and are checked. |
| Pipeline does not run after commit. | Commit message has `[skip ci]` or `[ci skip]` per supported rules, or other limits. | Read commit message and org policy; do not use skip CI to bypass required checks. |
| Pipeline exists yet cannot merge. | Missing approvals, unresolved tasks, failed build check, or lack merge rights. | Inspect PR merge checklist and branch restrictions separately. |

### Short Investigation Workflow

```text
1. Right repo and branch/tag?
2. Right commit/ref contains bitbucket-pipelines.yml?
3. Valid YAML and Pipelines enabled?
4. Branch event or tag event?
5. Which pattern is the most specific match? Is there a default fallback?
6. Are PR/custom/other triggers creating extra runs?
7. Did steps run and which command failed?
8. What are build status, approvals, merge checks, and merge permissions?
```

Bitbucket offers a **YAML configuration validator** in Pipelines docs/tools; use the appropriate validator before merging CI changes. A validator catches structural errors but does not prove scripts, credentials, or production deployments will succeed.

## 14. Scenario-Based Practice

**Scenario:** A team has sandbox repository `acme-dev/orders-api`. They want fast tests on all branches, full builds on `main` and `release/*`, and version checks when pushing `v*` tags. You are not asked to perform real deployments.

### Part A — Design the YAML

1. Create `bitbucket-pipelines.yml` at the root with the chosen technology `image`.
2. Write `pipelines.default` running a **real** test command.
3. Add `branches.main` running tests then build.
4. Add `branches.'feature/*'` running unit tests.
5. Add `branches.'release/**'` running tests then build.
6. Add `tags.'v*'` to validate and package on tag commits.
7. Reuse steps with YAML anchors if multiple selectors run similar commands.

If the repository does not use Node.js, replace `npm` commands with an appropriate test/build suite; the learning objective is **how pipelines are selected**, independent of programming language.

### Part B — Predict and Verify

No need to create every branch/tag for real. First fill in expected outcomes for these events:

| Event | Predicted Rule |
| --- | --- |
| Push `main` | ... |
| Push `docs/readme` | ... |
| Push `feature/SHOP-214` | ... |
| Push `feature/SHOP-214/ui` | ... |
| Push `release/2.0/rc1` | ... |
| Push tag `v2.0.0` | ... |
| Push tag `release/2.0.0` | ... |

Then pick **one sandbox branch** and **one non-release test tag** per your granted permissions. Inspect in Pipelines: commit SHA, ref, which steps ran, logs, and status.

### Part C — Self-Check Questions

1. Does `pipelines.default` only run on the default Git branch `main`?
2. When pushing `main` with both `default` and `branches.main` defined, which does Bitbucket choose?
3. Why doesn't `'feature/*'` match `feature/a/b`?
4. How does the `'**'` pattern differ from `'*'`?
5. Why must `'v*'` be wrapped in quotes in YAML?
6. Does tag `v1.2.0` automatically deploy to production simply because its name starts with `v`?
7. Why must you inspect `bitbucket-pipelines.yml` at the commit pointed to by a tag?
8. Can configuring `pull-requests` cause a PR to create an additional build alongside a branch pipeline?
9. Why does a passing test on an older commit not guarantee PR HEAD has been tested?
10. Do artifacts created in an earlier step automatically exist in a later step's container?
11. If a build is green yet `npm test` did not run, what should you check?
12. Why do service plans, branch restrictions, and deployment permissions still matter after configuring a tag pipeline?

**Hints:** (1) No, `default` is a branch fallback; (2) `branches.main`; (3) `*` does not match slashes; (4) `**` matches multiple levels; (5) `*` has special YAML meaning; (6) no, YAML only runs declared commands, deployments require controls; (7) pipelines read config at the target ref/commit; (8) yes; (9) source content has changed; (10) no, requires artifacts/storage; (11) script, exit code, and step; (12) to restrict who can release and protect secrets/environments.

## 15. Checklist Before Merging Pipeline Configuration

- [ ] `bitbucket-pipelines.yml` has the exact filename and is at the repository **root**.
- [ ] Pipelines is enabled and team members have necessary permissions to view/run.
- [ ] `default` is only used for branches without a dedicated selector.
- [ ] All critical branches (`main`, `develop`, `release/*`) have accurate rules.
- [ ] Patterns containing `*` are quoted, using `*`/`**` appropriately for naming conventions.
- [ ] Verified cases where specific rules override broad globs.
- [ ] Release tags follow a clear naming convention, e.g., `v1.2.0`.
- [ ] Tag pipeline runs on the **exact commit** containing reviewed YAML.
- [ ] Scripts actually exist, and runtimes/images and lockfiles match.
- [ ] Failing tests/builds return failing exit statuses; errors are never swallowed.
- [ ] Caches, artifacts, and container isolation are clearly understood.
- [ ] No real secrets exist in YAML, logs, or artifacts.
- [ ] Critical deployment tasks have proper permissions, environments, and approvals.
- [ ] PR pipelines/advanced triggers do not cause unintended duplication.
- [ ] Reviewers have inspected logs for the latest commit and corresponding merge checks.
- [ ] Tested with a sandbox branch/tag and recorded results.

## 16. Official References

- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/): enabling Pipelines, configuration file at root, and execution mechanics.
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): `default`, `branches`, `tags`, `pull-requests`, and advanced `triggers`.
- [Atlassian — Use glob patterns on the Pipelines YAML file](https://support.atlassian.com/bitbucket-cloud/docs/use-glob-patterns-on-the-pipelines-yaml-file/): `*`, `**` syntax, matching, and pattern precedence.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): configuration attributes and step/pipeline validity.
- [Atlassian — YAML anchors](https://support.atlassian.com/bitbucket-cloud/docs/yaml-anchors/): reusing steps with `&anchor` and `*alias`.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): environment variables, `BITBUCKET_BRANCH`, `BITBUCKET_TAG`, and secured variables.
- [Atlassian — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): custom pipelines and schedules.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): scripts, images, caches, artifacts, and isolated execution environments.

## Summary

To select the right Bitbucket Pipelines on Git events, remember **`default` is a branch fallback**, **`branches` picks pipelines by branch name or glob**, and **`tags` applies to matching Git tags**. With traditional selectors, a specific rule replaces fallbacks or broad patterns; `*` does not match slashes whereas `**` can. Write reusable test steps, push to **authorized branches/tags**, inspect logs by **commit SHA**, and cross-reference PR reviews and merge checks. Choosing when CI runs **does not replace** permission policies and release safety controls.
