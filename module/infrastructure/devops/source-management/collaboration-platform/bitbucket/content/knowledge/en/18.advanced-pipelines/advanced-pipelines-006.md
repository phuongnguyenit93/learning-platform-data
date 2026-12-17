# Sharing Configurations and Using Parent–Child Pipelines When Supported on Bitbucket Cloud

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **YAML anchors**, **shared pipeline configurations** (import/export), **parent/child pipelines**, and **Dynamic Pipelines**, and choose the right mechanism to avoid configuration duplication.
2. Identify **plan eligibility**: sharing Pipelines configurations is documented by Atlassian as a **Bitbucket Cloud Premium** feature; verify child pipeline support in the target workspace before adopting it.
3. Create a shared configuration file in the **same repository** using `definitions.pipelines` and import it via `definitions.imports`.
4. Export a pipeline from a shared repository with `export: true` and import it in **another repository in the same workspace**, using branches or tags per a versioning strategy.
5. Declare a **parent pipeline** using `step.type: pipeline` and `custom` to run a **child pipeline** within the same repository and commit.
6. Pass **input-variables** and **artifacts** across the parent–child boundary with valid syntax, understanding limits, permissions, disallowed variables, and troubleshooting.
7. Organize parallel testing, secret protection, runners, code reviews, branch restrictions, merge checks, and deployment policies when reusing configurations.
8. Verify outcomes via **run IDs, commit SHAs, resolved execution configs, artifacts, logs, and child statuses**, never mistaking "imported" for "tested and passed."

This lesson belongs to the **Advanced Pipelines** chapter of module **COLLABORATION_BITBUCKET**. The module teaches development teams to collaborate via workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security. As a workspace grows across many services, similar pipelines often lead to copied YAML, configuration drift, and difficult audits. This lesson covers **two Bitbucket Cloud scaling mechanisms when prerequisites are met**: sharing **definitions** and splitting **execution orchestration**.

> **Scope:** Bitbucket **Cloud**; do not apply this syntax to Bitbucket Data Center, Jenkins, or GitLab CI. Workspace, repository, tag, commit, branch names, and results are **hypothetical examples**. Features and limits evolve across plans and releases: verify current Atlassian documentation and test in a sandbox before enabling on production repositories. No command in this lesson performs live production deployments or mutates resources outside the exercise.

## 1. The Problem: Many Services, Many YAML Files, One CI Standard

Suppose workspace `acme-platform` contains:

- `checkout-api`: Node.js payments service.
- `catalog-api`: Node.js catalog service.
- `orders-web`: web application.
- `ci-standards`: repository managed by Platform Engineering.

Every repo must run lint, unit tests, and dependency scans before merging. If three repositories duplicate hundreds of lines of `bitbucket-pipelines.yml`, upgrading Node or adding a security gate forces manual edits across every file. Conversely, a single monolithic pipeline executing everything sequentially becomes slow and hard to inspect.

Two separate problems need distinct solutions:

1. **Configuration sharing:** "How do multiple pipelines share one YAML definition?" → **YAML anchors** or **shared pipeline import/export**.
2. **Execution splitting:** "How does one run orchestrate multiple independent step groups?" → **parent/child pipelines**, optionally running children in parallel.

A YAML reuse mechanism does not automatically spawn a **child pipeline**; conversely, a child pipeline does not automatically share YAML across repositories. They address two orthogonal axes: **configuration** and **orchestration**.

### 1.1. Decision Flowchart

```mermaid
flowchart TD
    A["Want to reduce duplication or split CI/CD?"] --> B{"Primary problem?"}
    B -- "Repeated YAML in same file" --> C["YAML anchors + aliases"]
    B -- "Reuse definitions" --> D{"Premium plan and<br/>same workspace?"}
    D -- "Yes" --> E["Shared Pipelines<br/>export/import"]
    D -- "No" --> F["Fallback: anchors, scripts,<br/>Docker images, templates"]
    B -- "Split run into modules" --> G{"Parent/Child supported?"}
    G -- "Yes" --> H["step type: pipeline<br/>custom child in same repo"]
    G -- "No" --> I["Use steps/stages/parallel<br/>or controlled orchestration API"]
    H --> J["Verify SHA, logs,<br/>artifacts, permissions, and gates"]
    E --> J
```

### 1.2. Comparison Table

| Mechanism | Scope | What is reused? | Key conditions / limits |
| --- | --- | --- | --- |
| **YAML anchors** | Within a single YAML file | Config blocks such as steps | Creates no child pipeline; does not import other files. |
| **Shared pipeline configurations** | Same repo or across repos in **the same workspace** | Pipeline YAML definitions | **Premium**, import/export, permission and version governance. |
| **Parent/Child pipelines** | **Same repository**, same commit | A pipeline invoked as a step from a parent | `type: pipeline`, child under `pipelines.custom`, **1 level** deep only. |
| **Parallel steps** | Within one pipeline | Concurrent step execution | Does not spawn separate child pipeline runs. |
| **Dynamic Pipelines** | Repo/workspace via Forge app | Transforms configuration **at runtime** | **Premium**, requires Forge app/provisioning and separate governance. |
| **API trigger** | Based on granted API/identity | Starts runs via REST API | No built-in parent–child linkage or automatic artifact sharing. |

**Section takeaway:** Pick the mechanism matching your problem and workspace plan—do not treat "reuse," "template," "trigger," and "child" as synonyms.

## 2. Verifying Feature Support and Permissions Before Configuring

### 2.1. Shared Configurations Are a Premium Feature

Per Atlassian's **Share Pipelines Configurations** page, using `definitions.imports` and `export: true` to share pipeline definitions is **Bitbucket Cloud Premium only**.

Before using it:

1. Open **Workspace settings / Plan details** and verify the active plan.
2. Confirm both the **exporting** and **importing** repositories reside in the **same workspace** for cross-repo imports.
3. Verify Bitbucket Pipelines is enabled and `bitbucket-pipelines.yml` exists on the target branch/commit.
4. Confirm authors editing YAML have proper repository permissions.
5. Start with a sandbox repo rather than modifying CI across production repositories directly.
6. If the feature is unavailable on your plan, use the fallback patterns in section 13 instead of trying to work around plan gates.

**Note:** Sharing configuration **within the same repository** using the Premium import mechanism is still distinct from basic YAML anchors. Without Premium, you can still use **anchors within a single YAML file** without import/export.

### 2.2. Verify Parent/Child Availability in Your Environment

Atlassian provides dedicated documentation for **Parent/Child Pipelines** and `Child pipeline step options`. Although documented for **Bitbucket Cloud**, do not assume "my account can definitely run it" just from reading web syntax. Verify:

- Does the target Bitbucket Cloud workspace/repo validator accept `type: pipeline`?
- Does the YAML on the target branch define `pipelines.custom.<child-name>`?
- Does the runner/user have pipeline permissions and sufficient build minutes, concurrency, and runner capacity?
- Are parallel execution, artifacts, variables, and downstream deployment steps compatible with your actual flow?
- Do security policies block untrusted PR/fork code from reading secrets or using internal runners?

**Do not claim child pipelines are Premium-only unless official feature documentation states that condition**; verify real availability against your workspace plan. For shared configurations, the Premium requirement is explicitly documented.

### 2.3. Pipeline Editing Permissions and Merge Controls

`bitbucket-pipelines.yml` is **executable code that runs shell commands**. Anyone able to edit YAML can alter tests, dependencies, secrets usage, runner selection, and release behavior. Therefore:

- Review CI edits via pull requests with clear owners.
- Protect `main` and release branches with **branch restrictions** and **merge checks** per policy.
- Repositories exporting shared YAML need Platform Engineering ownership plus versioning and approval workflows.
- Apply least privilege to secured/deployment variables and tokens.
- Isolate internal runners; never let untrusted fork code exercise production privileges.
- Never treat a "SUCCESSFUL" build alone as proof that all tests, scans, and deployment gates passed.

## 3. Reducing Duplication in One File with YAML Anchors

A **YAML anchor** names a configuration block, and an **alias** references it. Bitbucket Pipelines supports this natively within a file without needing a separate exporting repository.

### 3.1. `&` and `*` Example

```yaml
image: node:22

definitions:
  steps:
    - step: &unit-tests
        name: Unit tests
        script:
          - npm ci
          - npm test

pipelines:
  branches:
    develop:
      - step: *unit-tests
    main:
      - step: *unit-tests
```

In this snippet:

- `&unit-tests` attaches an anchor to the step object.
- `*unit-tests` reuses that step across branches.
- Updating `npm test` in the anchor updates every alias site.
- No **child pipeline run** is created; Bitbucket simply runs the steps inside the triggered pipeline.

This file works only if the Node.js repo has `package.json` with a valid `test` script, and `npm ci` requires a matching lockfile.

### 3.2. Overriding Fields with `<<:`

```yaml
image: node:22

definitions:
  steps:
    - step: &base-checks
        name: Default checks
        script:
          - npm ci
          - npm test

pipelines:
  branches:
    develop:
      - step: *base-checks
    main:
      - step:
          <<: *base-checks
          name: Checks on main
```

`<<: *base-checks` pulls fields from the base mapping, and `name` overrides the step name locally. Do not apply merge keys blindly to lists like `script`; overriding a list **replaces the entire original list**.

### 3.3. When Are Anchors Insufficient?

- Sharing configurations across **multiple files or repositories**.
- Having a Platform team maintain **one YAML source of truth** across the workspace.
- Pinning and upgrading shared pipeline versions independently per repository.
- Creating a **child run** with isolated status, variables, and artifact boundaries.

Standard YAML anchors are scoped to **a single YAML document**; do not expect `*unit-tests` in another file to work across files without an import mechanism.

## 4. Shared Pipelines Within the Same Repository (Premium)

### 4.1. Layout

Repository `checkout-api` contains:

```text
checkout-api/
├── bitbucket-pipelines.yml
└── .bitbucket/
    └── shared-pipelines.yml
```

`.bitbucket/shared-pipelines.yml` holds reusable **pipeline definitions**; the root `bitbucket-pipelines.yml` **imports** them per trigger. This reuses **YAML definitions** within the same repository without creating extra repositories, child runs, or special steps.

### 4.2. Shared File: `.bitbucket/shared-pipelines.yml`

```yaml
definitions:
  pipelines:
    lint-and-unit:
      - step:
          name: Lint and unit test
          image: node:22
          script:
            - npm ci
            - npm run lint
            - npm test
```

Atlassian documentation requires shared YAML files outside the root file to end with `*pipelines.yml`; `.bitbucket/shared-pipelines.yml` is a supported example. Place shareable definitions under **`definitions.pipelines`**, not `pipelines.custom`, in this exported file.

You do not need `export: true` when importing only **within the same repository and current ref**, limiting unnecessary sharing scope.

### 4.3. Root File: `bitbucket-pipelines.yml`

```yaml
definitions:
  imports:
    local-checks: .bitbucket/shared-pipelines.yml

pipelines:
  pull-requests:
    "**":
      import: lint-and-unit@local-checks
  custom:
    verify-on-demand:
      import: lint-and-unit@local-checks
```

Explanation:

1. `definitions.imports` binds alias **`local-checks`** to the file path.
2. `lint-and-unit` is the pipeline name under `definitions.pipelines` in the shared file.
3. `import: lint-and-unit@local-checks` follows **`pipeline-name@import-source-name`**.
4. Shared definitions can be used under PR or custom triggers per documentation.
5. `npm ...` commands execute **inside the importing repository's checkout**, without cloning another repo.

**Key distinction:** `import` is not `type: pipeline`. `import` resolves a **YAML definition to configure a pipeline**, whereas a child step spawns **a nested child run while the parent is executing**.

### 4.4. Verifying Effectiveness

1. Confirm Premium plan eligibility and that the shared file exists on the executed branch/commit.
2. Verify the `.bitbucket/shared-pipelines.yml` path casing and suffix.
3. Confirm `lint-and-unit` exists under `definitions.pipelines`.
4. Run a `custom` pipeline in a sandbox without production commands.
5. Record the pipeline run, SHA, and actually imported steps; inspect logs to verify `npm test` executed.
6. If the UI editor validator does not validate the auxiliary file directly, verify syntax against docs and test with a real run.

**Never equate "valid import" with "code passed tests."** An import merely supplies the definition; checks can still fail due to dependencies, scripts, network rules, or runners.

## 5. Sharing Pipelines Across Repositories in the Same Workspace (Premium)

### 5.1. Platform Engineering Use Case

Platform Engineering wants `checkout-api`, `catalog-api`, and `orders-web` to share a standard test definition without copying `npm ci`, `npm test`, or scanners into every YAML file. They create a dedicated repository:

```text
Workspace: acme-platform
Exporter repository: ci-standards
Exporter file: .bitbucket/shared-pipelines.yml

Importer repositories:
- checkout-api
- catalog-api
- orders-web
```

Repositories **must belong to the same workspace** per current shared configuration documentation. This does not import YAML from GitHub, external workspaces, or arbitrary URLs.

### 5.2. Exporting File in `ci-standards`

```yaml
export: true

definitions:
  pipelines:
    org-node-checks:
      - step:
          name: Organization Node checks
          image: node:22
          script:
            - npm ci
            - npm run lint
            - npm test
```

Save this file on a governed branch/tag, e.g., `.bitbucket/shared-pipelines.yml`.

`export: true` **must sit at the root of the YAML file**, not nested under `definitions` or `pipelines`. It allows **other repositories in the same workspace** to import the published definitions. Treat enabling `export: true` as publishing a workspace-wide CI contract requiring owner approval.

**Never** place private keys, tokens, passwords, customer data, or hardcoded secrets in an exported file; other repositories in the workspace could inspect or infer config details even if users lack direct read access to the exporter source repo.

### 5.3. Importing File in `checkout-api` — Pinning by Tag

```yaml
definitions:
  imports:
    platform-checks: ci-standards:v1.2.0:.bitbucket/shared-pipelines.yml

pipelines:
  branches:
    main:
      import: org-node-checks@platform-checks
  custom:
    verify-platform-checks:
      import: org-node-checks@platform-checks
```

For this YAML to run:

- The workspace must be on a plan supporting **shared pipeline configurations**.
- `ci-standards` must reside in the **same workspace**.
- Git tag `v1.2.0` must **actually exist** in the exporter repository.
- The exported file must exist at that path with `export: true`.
- `org-node-checks` must be defined under `definitions.pipelines`.
- Importer `checkout-api` must contain the dependencies and scripts `npm` expects.
- The running pipeline must receive appropriate scopes/secrets in the importer; it does not inherit the exporter's credentials.

Per documentation, import sources follow one of three forms:

```text
<file-path>                             # Same repository, same current ref
<exporting-repo-slug>:<branch-or-tag>  # bitbucket-pipelines.yml of exporting repo
<exporting-repo-slug>:<branch-or-tag>:<file-path>
                                        # Another YAML file in exporting repo
```

Declare an alias under `definitions.imports` and reference it as:

```text
<pipeline-name>@<import-source-alias>
```

**Do not include the workspace slug in the import reference** when the contract specifies only repository slug and ref within **the same workspace**. Do not arbitrarily pass a commit SHA instead of a branch/tag if the documented syntax specifies branches/tags.

### 5.4. Importing from Another Repository's Root File

If the exporting repo puts shared definitions directly in `bitbucket-pipelines.yml`, the import source only needs **repository slug + ref**:

```yaml
# In the importing repository
definitions:
  imports:
    platform-defaults: ci-standards:main

pipelines:
  custom:
    check-on-demand:
      import: org-node-checks@platform-defaults
```

Prerequisite: **`bitbucket-pipelines.yml` in `ci-standards`** must have `export: true` at root and define `org-node-checks` under `definitions.pipelines`. This differs from the `:file-path` form in the previous example.

### 5.5. Importing by Branch vs. Tag

| Import source reference | What config is loaded at runtime? | Best suited for | Risk |
| --- | --- | --- | --- |
| `ci-standards:main` | HEAD of `main` in exporter at import time | Centralized updates, continuous testing | One merge in exporter immediately alters CI across many repos. |
| `ci-standards:v1.2.0` | Commit pointed to by tag `v1.2.0` | Stable CI releases, versioned rollouts | Must bump tags in every importer to adopt updates. |
| `ci-standards:main:.bitbucket/shared-pipelines.yml` | File path at HEAD of `main` | Sharing from a dedicated YAML file | Risk of uncontrolled upstream config changes. |
| `ci-standards:v1.2.0:.bitbucket/shared-pipelines.yml` | File path at tag `v1.2.0` | Explicit version governance | Tags must be protected so published tags aren't moved. |

**Production recommendation:** Use **immutable release tags per policy**, backed by PR reviews and changelogs in the exporting repo. For sandboxes or automatic rollouts, branch HEAD is flexible but requires strict upstream change control.

### 5.6. Rerunning the Whole Pipeline vs. Rerunning One Step

An important detail in Atlassian documentation:

- **Rerunning the entire pipeline** imported from a branch: the configuration **is re-imported** at rerun time. If the exporter's branch moved, the rerun may pull the new YAML even though the importer's commit did not change.
- **Rerunning a single step**: that step **retains its configuration from the initial run** rather than fetching a newer exported version.

Example:

```text
T1: importer run #501 imports ci-standards:main at commit X.
T2: platform team edits exporter YAML; main is now at commit Y.
T3: rerun entire pipeline #501 -> may import config Y.
T4: rerun only the failed step -> retains step config from initial run.
```

That is why you should log **the ref and resolved revision of shared configurations**, not only the source code SHA. When investigating a seemingly unreproducible build error, always ask "which config revision did this pipeline import?"

### 5.7. Import Rules and Limits

Per Share Pipelines Configurations documentation:

1. **Maximum of 50 import sources** declared in one pipeline file.
2. Imported pipeline names require an **exact match**; glob matching on pipeline names is not supported.
3. Shared configs work only within the **same workspace**.
4. Cross-repo imports require `export: true`; same-repo same-file imports do not.
5. Importing from **another ref of the same repository** requires `export: true` when using the repo/ref syntax.
6. Shared definitions can be invoked across multiple Bitbucket pipeline start conditions.
7. Inline import syntax like `repo-slug:ref:pipeline-name` exists as **legacy**, while Atlassian recommends explicit `definitions.imports`.

Example importing from a different tag in the same repo (requires `export: true` per cross-ref contract):

```yaml
definitions:
  imports:
    pinned-same-repo: checkout-api:v1.2.0:.bitbucket/shared-pipelines.yml

pipelines:
  custom:
    pinned-check:
      import: org-node-checks@pinned-same-repo
```

Like all import examples, this is valid only if the file and tag genuinely exist in the repository.

### 5.8. Inheritance of Variables, Secrets, Images, and Caches

This is the area **most likely to cause security or behavior surprises** when importing from another repository.

**Variables and secrets:**

- Imported steps use **variables and secrets from the importing repository** under its applicable scopes.
- **Values of variables/secrets from the exporting repository are not transferred** to the importer.
- If an exported script references `$PACKAGE_TOKEN` and the importer defines a variable with that name, the script uses the importer's value within the importer's permission context.
- Therefore, **never hardcode real tokens inside an exported YAML file**; manage secrets and permissions independently per importer.
- For custom pipelines using shared configurations, Atlassian documents a **known limitation**: runtime input variables entered in the UI **may not pass through to the imported pipeline execution**; **defaults defined in the exported config** are used instead. Test carefully before relying on runtime inputs.

**Global options and definitions:**

When both the exporter and importer declare global options such as `image`, `clone`, `size`, `max-time`, `docker`, or colliding `caches`/`services` definitions, documentation notes that **the exporting repository's values take precedence** for the imported pipeline.

Example:

```text
Exporter: image=node:22, service redis:6
Importer: image=node:20, service redis:7
Imported pipeline: may run using the exporter's image/services.
```

Before running an imported pipeline on sensitive workloads, inspect the **exporter's configuration** as well: reading only the importer's `bitbucket-pipelines.yml` does not reveal the full runtime image or services.

### 5.9. Shared YAML Does Not Automatically Share Exporter Script Files

Suppose the exporter contains:

```text
ci-standards/
├── .bitbucket/shared-pipelines.yml
└── scripts/security-check.sh
```

If the shared YAML runs:

```yaml
script:
  - ./scripts/security-check.sh
```

that **does not automatically place `security-check.sh` into the importer's workspace**. Per Atlassian's KB, shared configs share only **YAML definitions**, without granting read/clone access to the exporter's Git contents.

Proper options:

- Place reviewed scripts inside each importing repository (or distribute them as versioned packages).
- Package tooling inside a **versioned/digest-pinned Docker image** with secure pull permissions.
- Fetch scripts from an approved source verified by checksum/signature with least privilege **if permitted by policy**.
- Use standardized container steps rather than executing unverified scripts fetched directly from the Internet.

Never "solve" this with `curl URL | sh` running arbitrary code or by distributing a broad Git access token to every importer.

## 6. Governing Changes to Shared Configurations

### 6.1. Ownership Model

Repository `ci-standards` should have:

- **Owner**: Platform Engineering team responsible for exported YAML content.
- **Code owners/reviewers**: engineers knowledgeable in CI security, images, secrets, and build minutes.
- **Branch restrictions**: restricting who can push to `main` or create official tags.
- **Pull requests and merge checks**: validating YAML and assessing downstream importer impact.
- **Changelog / release notes**: highlighting notable changes, breaking updates, and rollback steps.
- **Consumer registry**: tracking which repos track a live branch vs. pinned tags.

Do not grant overly broad write permissions to the exporter repo, because **one upstream edit can affect pipelines across the workspace**.

### 6.2. Controlled Release Workflow

```mermaid
flowchart TD
    A["PR into exporter repo"] --> B["Security/YAML review<br/>and config unit tests"]
    B --> C["Run canary importer<br/>in sandbox"]
    C --> D{"Evidence passes?"}
    D -- "No" --> E["Fix exporter, retest"]
    E --> B
    D -- "Yes" --> F["Create controlled tag v1.3.0"]
    F --> G["PRs updating import ref<br/>in consumer repos"]
    G --> H["Review/CI/merge checks<br/>per importer"]
    H --> I["Monitor runs + rollback<br/>via prior tag if needed"]
```

This is a recommended production workflow, not an automatic Bitbucket-enforced sequence. Each importing repo keeps its own lifecycle and must pass its own reviews and CI per policy.

### 6.3. Recording Configuration Evidence

```text
Importing repository: acme-platform/checkout-api
Source commit: <FULL_SHA>
Pipeline run: <RUN_LINK_AND_NUMBER>
Imported name: org-node-checks
Import source: ci-standards:v1.2.0:.bitbucket/shared-pipelines.yml
Exporter ref/commit: <TAG_AND_RESOLVED_SHA>
Actual image/tools: <FROM_CONFIG_AND_LOG>
Status/tests: <ACTUAL_RESULTS>
Reviewer: <APPROVED_USER_OR_TEAM>
```

Never fabricate "PASS" or hypothetical SHAs as if a run occurred. If a pipeline imports a branch HEAD, record **the exporter revision resolved at import time** when reproducibility is required.

## 7. Parent/Child Pipelines: One Pipeline Invoking Another

### 7.1. Definition and How It Differs from `import`

In Bitbucket Cloud, a **parent pipeline** runs a step of `type: pipeline` to launch a **child pipeline** declared under `pipelines.custom` in **the same repository**. The child gets its own run and steps while being orchestrated by the parent.

Basic flow:

1. Parent starts via `default`, `branches`, `pull-requests`, or `custom`.
2. Parent executes prerequisite steps, such as building a file.
3. Upon reaching a step with `type: pipeline`, Bitbucket launches the named `custom` child.
4. Child executes on the **same repository and exact same commit** as the parent.
5. Parent **waits** for the child to finish; the parent step's status reflects the child's outcome.
6. If the child succeeds, the parent proceeds to the next step; if the child fails, the parent reflects the failure under default rules.

**No new Git push is needed** to invoke a child: the parent triggers it at runtime upon reaching that step. **`type: pipeline` cannot clone or run a pipeline from another repository**: it is not cross-repo config import.

### 7.2. Relationship Diagram

```mermaid
flowchart TD
    P["Parent run: main @ SHA A"] --> B["Build / validate inputs"]
    B --> C["step type: pipeline<br/>custom: child-check"]
    C --> D["Child run: same repo<br/>same SHA A"]
    D --> E["Child steps:<br/>validate/test/report"]
    E --> F{"Child result"}
    F -- "Successful" --> G["Parent continues:<br/>read report/evaluate"]
    F -- "Failed / stopped" --> H["Parent step fails<br/>does not pass gate"]
```

### 7.3. Minimal Example: Parent Calling Child

**Single `bitbucket-pipelines.yml` file in a sandbox repo:**

```yaml
image: alpine:3.20

pipelines:
  custom:
    parent-check:
      - step:
          name: Prepare parent
          script:
            - echo "Preparing parent run"

      - step:
          name: Start child
          type: pipeline
          custom: child-check

      - step:
          name: Final parent check
          script:
            - echo "Child completed successfully"

    child-check:
      - step:
          name: Check inside child
          script:
            - echo "Running child pipeline"
            - test -n "$BITBUCKET_COMMIT"
```

Key points:

- `parent-check` is a custom pipeline triggered **manually** from the UI; defining it does not auto-run it.
- `child-check` is also a custom pipeline, invoked by the parent via `type: pipeline`.
- `type: pipeline` sits **inside the step**, and `custom: child-check` must match the child's name **exactly** (case-sensitive).
- A child-trigger step **must not contain `script`**; executable commands live **inside the child definition**.
- A child can contain multiple steps tracked independently by Bitbucket while the parent waits.
- `child-check` must exist under `pipelines.custom` in **the active repo and revision**.

This example runs only `echo` and `test`, makes no internal network calls, performs no deployment, and uses no secrets.

### 7.4. Testing in the UI

1. Enable Bitbucket Pipelines on the sandbox repository per policy.
2. Create a branch and place `bitbucket-pipelines.yml` at the root.
3. Commit, push, and open a PR to review the YAML and scripts.
4. Once the repo/branch is permitted to run, go to **Pipelines → Run pipeline**.
5. Select the branch containing both custom definitions and choose `parent-check`.
6. Run it and inspect the **Start child** step alongside the linked child run.
7. Read child logs and the parent step status.
8. Record the commit SHA, build numbers/run links, and conclusions strictly from observed facts.

If the editor or API rejects `type: pipeline`, check workspace plan and feature availability—never substitute an arbitrary `pipe:` and claim you implemented parent/child pipelines.

## 8. Passing Variables to a Child Pipeline

### 8.1. Which Variables Are Available by Default?

Because the child runs in **the same repository**, workspace/repository variables available in that context follow normal scoping rules, and built-in variables reflect the child's run. However:

- **Custom input variables**, **output variables**, and runtime values from the parent **do not appear automatically** in the child.
- You must pass them explicitly via `input-variables` on the child-trigger step to forward a parent runtime value.
- **Secured variables cannot be passed via `input-variables`** per documentation; referencing a secured variable there causes the step to fail.
- This **does not mean** you may print secured repository variables inside child logs: secrets remain subject to policies, scoping, and execution controls.

### 8.2. Example Passing Static Values and Built-In Variables

```yaml
image: alpine:3.20

pipelines:
  custom:
    parent-with-input:
      - step:
          name: Invoke QA child
          type: pipeline
          custom: qa-child
          input-variables:
            TEST_LEVEL: basic
            SOURCE_COMMIT: $BITBUCKET_COMMIT

    qa-child:
      - step:
          name: QA summary
          script:
            - echo "Level is $TEST_LEVEL"
            - echo "Commit is $SOURCE_COMMIT"
            - test "$TEST_LEVEL" = "basic"
```

`input-variables` is a `KEY: VALUE` **mapping**, unlike the `- name:` list syntax used when declaring manual inputs on a standalone custom pipeline.

Here, `TEST_LEVEL` is a static string and `SOURCE_COMMIT` explicitly forwards a built-in variable. No tokens, passwords, or sensitive emails are passed.

### 8.3. Forwarding an Output Variable from an Earlier Step

In the parent, a preceding step can emit a value:

```yaml
image: alpine:3.20

pipelines:
  custom:
    parent-variable-demo:
      - step:
          name: Produce build label
          script:
            - echo "BUILD_LABEL=qa-example" >> "$BITBUCKET_PIPELINES_VARIABLES_PATH"
          output-variables:
            - BUILD_LABEL

      - step:
          name: Call child with label
          type: pipeline
          custom: show-label
          input-variables:
            CHECK_LABEL: $BUILD_LABEL

    show-label:
      - step:
          name: Read input label
          script:
            - test "$CHECK_LABEL" = "qa-example"
            - echo "Label accepted"
```

This creates only a non-sensitive label. `output-variables` belongs on a **normal shell step** in the parent, not on a `type: pipeline` step. If an environment does not support output variables, verify documentation and adapt rather than relying on unset values.

### 8.4. Variable Naming Rules and Limits

| Property | Documented rule |
| --- | --- |
| `input-variables` | Key → value mapping on the child-trigger step |
| Variable names | ASCII letters, digits, and `_`; **cannot start with a digit** |
| Count limit | **Maximum 20** input variables per `type: pipeline` step |
| Value format | Static value or **`$NAME` as the entire value** referencing an allowed variable |
| Undefined variable | Referencing an undeclared/unset variable can fail the parent step |
| Secured variables | **Cannot be passed** via `input-variables` |
| Repository/workspace variables | Available in the child per repo context and security policies |

Invalid examples:

```yaml
input-variables:
  API_SECRET: $PRODUCTION_API_KEY     # Cannot pass secured secrets
  1TEST: "smoke"                     # Name starts with a digit
  VERSION: "v-$BITBUCKET_BUILD_NUMBER" # Do not mix text interpolation here
```

To construct a value like `v-123`, generate an output variable in a preceding parent step or compute it safely inside the child, passing `$NAME` cleanly where supported.

### 8.5. Security When Using Inputs

- Pass only **non-sensitive** parameters such as test suite name, check level, or module name.
- Validate `TEST_LEVEL` against an allowlist inside the **child script**; never blindly trust forwarded inputs.
- Never run `eval "$USER_INPUT"` or build shell commands dynamically from unvalidated inputs.
- Never assume input variables replace **deployment permissions**: deployment permissions and approvals are separate layers.
- Log only parameters genuinely needed for audit trails; never log tokens or secrets.

## 9. Transferring Artifacts Between Parent and Child

### 9.1. Bidirectional and Two-Layer Declarations

A parent can pass an artifact to a child, and a child can return a report back to the parent. Documentation defines:

- `artifacts.upload` **on the child-trigger step**: selects existing parent artifacts to **send into the child**.
- `artifacts.download` **on the child-trigger step**: selects child-produced artifacts to **bring back to the parent** after the child succeeds.

The **file-producing steps** themselves must still declare normal `artifacts`. Simply listing a filename on the child-trigger step **does not generate the file**.

### 9.2. Complete Example: Build Input → Child Creates Report → Parent Verifies

```yaml
image: alpine:3.20

pipelines:
  custom:
    parent-artifact-demo:
      - step:
          name: Prepare input artifact
          script:
            - echo "test-data-v1" > input.txt
          artifacts:
            - input.txt

      - step:
          name: Run validation child
          type: pipeline
          custom: validate-input
          input-variables:
            CHECK_LEVEL: strict
          artifacts:
            upload:
              - input.txt
            download:
              - report.txt

      - step:
          name: Parent verifies report
          script:
            - test -s report.txt
            - grep -q "RESULT=OK" report.txt
            - echo "Child report verified"

    validate-input:
      - step:
          name: Validate the input
          script:
            - test -s input.txt
            - test "$CHECK_LEVEL" = "strict"
            - echo "RESULT=OK" > report.txt
            - echo "LEVEL=$CHECK_LEVEL" >> report.txt
          artifacts:
            - report.txt
```

Step-by-step walkthrough:

1. Parent creates `input.txt` and declares it as a pipeline artifact.
2. Child-trigger step sets `artifacts.upload: [input.txt]`, delivering the file to the child.
3. Child verifies the file and `CHECK_LEVEL`, then writes `report.txt`.
4. Child declares `report.txt` as an output artifact of its execution step.
5. Parent receives `report.txt` via `artifacts.download` **only after the child succeeds**.
6. The downstream parent step **must explicitly verify the file exists and is non-empty** rather than assuming downloads always produce files.

This minimal example runs on Alpine with zero npm dependencies, secrets, or external services.

### 9.3. Important Matching Rules

Per documentation:

- Reference artifacts by their **declared artifact name** or **exact path**.
- A glob like `dist/**` declared on the producer **does not automatically match** `dist/app.js` by name/path: align declarations with the exact artifact definition.
- When multiple steps produce an artifact of the same name, the system may select the **most recent** one per rules.
- If a listed artifact in `upload`/`download` is not found, Bitbucket may **skip it silently without raising an error**.
- Files from a child return to the parent **only when the child succeeds**.
- Limit of **at most 20 upload and 20 download artifacts** per child-trigger step.

Because missing files may not fail the child-trigger step immediately, consuming steps must verify presence and integrity using `test -f`/`test -s`, checksums, and content checks.

### 9.4. Artifacts Are Not Long-Term Release Storage

Pipeline artifacts exist to **move data during a CI lifecycle**; never treat them as an immutable registry, Git commit, or Bitbucket Downloads. For critical build packages:

- Record source SHA and file checksums.
- Publish releases requiring retention to an approved artifact registry or object store.
- Never pass tokens or PII via artifacts where prohibited by policy.
- If a child scans an image or binary slated for deployment, verify **the exact scanned artifact** is the one deployed by the parent.

## 10. Running Multiple Child Pipelines in Parallel and Understanding Limits

### 10.1. Parallel Children

When independent tasks like dependency checks and license audits do not depend on each other's outputs, the parent can invoke multiple children inside **`parallel`**. The parent waits for all branches to finish.

```yaml
image: alpine:3.20

pipelines:
  custom:
    parallel-audit-parent:
      - step:
          name: Prepare candidate
          script:
            - echo "candidate-for-demo" > package.txt
          artifacts:
            - package.txt

      - parallel:
          - step:
              name: Security demo
              type: pipeline
              custom: security-child
              artifacts:
                upload:
                  - package.txt
                download:
                  - security-report.txt

          - step:
              name: License demo
              type: pipeline
              custom: license-child
              artifacts:
                upload:
                  - package.txt
                download:
                  - license-report.txt

      - step:
          name: Collect reports
          script:
            - test -s security-report.txt
            - test -s license-report.txt
            - echo "Both demo reports are present"

    security-child:
      - step:
          name: Create mock security report
          script:
            - test -s package.txt
            - echo "DEMO_SECURITY_REPORT_ONLY" > security-report.txt
          artifacts:
            - security-report.txt

    license-child:
      - step:
          name: Create mock license report
          script:
            - test -s package.txt
            - echo "DEMO_LICENSE_REPORT_ONLY" > license-report.txt
          artifacts:
            - license-report.txt
```

**Important note:** Both reports here contain **mock content** purely to teach artifact passing. `echo "DEMO..."` **performs no real security or license scan**; never use mock results for merge checks or release approvals.

### 10.2. Conditions for Parallel Execution

| Condition | Why it matters |
| --- | --- |
| Independent child tasks | One child must not mutate shared state unexpectedly read by another. |
| Adequate runner/build minutes | Parallelism increases concurrency and minute consumption. |
| Distinct artifact names or clear rules | Prevents reports from colliding or overwriting across children. |
| Timeouts configured | A hung child stalls the parent indefinitely otherwise. |
| Idempotent operations | Retries/reruns must not create duplicate issues, packages, or deployments. |
| Parent inspects results | A failed child must not be glossed over as if the whole group passed. |

### 10.3. Parent/Child Limits in Atlassian Documentation

| Limit | Value / meaning |
| --- | --- |
| **Nesting depth** | **1 level**: parent → child; **a child cannot invoke another child**. |
| **Number of `type: pipeline` steps** | **Maximum 20** per pipeline. |
| **`input-variables`** | **Maximum 20** per child-trigger step. |
| **Artifacts uploaded to child** | **Maximum 20** `upload` entries per child-trigger step. |
| **Artifacts downloaded from child** | **Maximum 20** `download` entries per child-trigger step. |
| **Child location** | Defined under **`pipelines.custom` in the same repository**. |
| **Commit** | Child runs on the **exact same commit** as parent. |
| **Deployment** | Deployment steps/stages are **not allowed** inside a child, nor `deployment` on a `type: pipeline` step. |
| **Manual steps** | A child may pause on supported manual steps; the parent indicates action needed and waits. |

For multi-tier needs (parent → child → grandchild) or cross-repo orchestration, redesign at the parent level using parallel steps, shared definitions, or an approved external orchestrator rather than trying to circumvent the one-level limit with unsupported YAML.

### 10.4. Attributes NOT Allowed on `type: pipeline` Steps

Per **Child pipeline step options**, the trigger step **does not execute its own script**; it launches a child run. Several normal step properties are **unsupported** here:

```text
script            # Does not run on child-trigger step
deployment        # Unsupported
image
runs-on
size
runtime
clone
caches
oidc
output-variables
stage
```

Place execution environment settings like `image`, `runs-on`, `caches`, and `script` **on regular steps inside the child definition**, not on the trigger step.

**INVALID** example:

```yaml
- step:
    name: Wrong child trigger
    type: pipeline
    custom: security-child
    image: alpine:3.20  # Wrong: image belongs on the child's real step
    script:
      - echo "This is not executed here"
```

**VALID** example:

```yaml
- step:
    name: Trigger security child
    type: pipeline
    custom: security-child
```

The `security-child` definition holds its own valid steps with `image` and `script`.

## 11. Deployments, Reviews, and Merge Checks in Parent–Child Architectures

### 11.1. Why Must Deployments Stay in the Parent?

Bitbucket Cloud forbids **deployment steps/stages inside child pipelines**, and `type: pipeline` trigger steps cannot carry `deployment`. Thus, in a workflow with:

1. Build package.
2. Child A runs integration tests.
3. Child B runs dependency/license/security scans.
4. Merge policy and release owner approve.
5. **Deploy staging**.

the deploy step must be a **valid step/stage in the parent** running after required checks pass. Children can **produce evidence** (test reports, scanned artifacts), but cannot act as deployment environments themselves.

### 11.2. Release Gate Flowchart

```mermaid
flowchart TD
    A["PR + source SHA"] --> B["Build and baseline tests"]
    B --> C["Parent invokes children<br/>security + integration"]
    C --> D{"All results<br/>meet criteria?"}
    D -- "No" --> E["Stop / report failure<br/>do not bypass merge checks"]
    D -- "Yes" --> F["Code review + merge policy<br/>per branch"]
    F --> G["Authorized merge"]
    G --> H["Parent release workflow<br/>verified artifact"]
    H --> I["Staging deployment<br/>with proper permissions"]
    I --> J["Smoke/health checks<br/>and release record"]
```

**Note:** A parent pipeline running on an unmerged PR **does not automatically gain deployment permission**. The diagram separates PR checks from post-merge release workflows. If the team runs a separate pipeline on `main`, reconcile SHAs and artifacts across both flows.

### 11.3. Merge Checks Must Match the Right Revision

When using parent/child in code reviews:

- Reviewers must know which PR source SHA was built.
- A `Successful` child confirms only that **the steps in that child** completed.
- Parent status reflects overall flow status, yet does not replace **required approvals**, unresolved tasks, or branch restrictions.
- Once a PR receives a new commit, older runs are stale evidence for the new revision.
- When CI imports shared config from a live branch, the YAML version **can change** on a full-pipeline rerun; always verify the resolved configuration used.
- Never allow bots to edit upstream YAML to replace mandatory tests with `echo "pass"`.

### 11.4. Running on Self-Hosted Runners

A child can contain normal steps targeting a **self-hosted runner** if supported and configured on the repository:

```yaml
pipelines:
  custom:
    runner-child:
      - step:
          name: Test on internal sandbox runner
          runs-on:
            - self.hosted
            - linux
          script:
            - echo "Sandbox runner job"
```

Prerequisites: labels, runner type, network permissions, and capacity must match. **Never** put `runs-on` on the parent's `type: pipeline` step; runner selection belongs on the executing steps inside the child.

Because runner jobs can access internal networks and host filesystems, never expose production runners or credentials to unvetted fork PRs.

### 11.5. Using Webhooks or APIs to Trigger Runs

Webhooks like `repo:push`, `pullrequest:created`, or `pullrequest:fulfilled` can trigger external systems to request pipeline runs. However:

- Webhook retries can spawn duplicate runs if receivers are not idempotent.
- Merging a PR can fire both PR events and target-branch push events.
- Triggering a pipeline via REST API **does not automatically establish a parent/child relationship** unless the run itself contains a `type: pipeline` step.
- For releases, lock operations by **repository UUID + commit SHA + artifact digest + environment** to avoid duplicate deployments.
- Verify permissions and merge checks directly from the source system rather than trusting unsigned webhook bodies.

## 12. Dynamic Pipelines: How They Differ from Shared Configs and Children

**Dynamic Pipelines** is a **Bitbucket Cloud Premium** feature using a **Forge** app to **transform pipeline definitions at runtime** before execution—for example, enforcing approved base images or selecting runners based on workspace rules.

Differences:

| Mechanism | When it acts | Why use it |
| --- | --- | --- |
| YAML anchors | While parsing a single YAML file | Reduce repetition within one file. |
| Shared import/export | When resolving imported YAML definitions | Centralize CI configurations within a workspace. |
| Parent/Child | **At runtime** when parent hits a `type: pipeline` step | Split execution into modules with controlled variable/artifact boundaries. |
| Dynamic Pipelines | When Forge middleware **transforms pipeline config** | Enforce organization-wide policies or dynamic orchestration at repo/workspace level. |

A workspace can combine these mechanisms where supported, but you must test the **final resolved configuration**, not just the raw file committed to Git.

### 12.1. Workspace-Wide Dynamic Pipeline Risks

Per Atlassian, a workspace-level dynamic pipeline provider affects **every pipeline run in the workspace**. One bug in the Forge app or policy logic can break builds across dozens of repositories.

Governance requirements:

1. Installed by authorized admins with clear operational ownership.
2. Canary/sandbox testing before rolling out workspace-wide.
3. Rollback plans and build-failure monitoring.
4. Avoiding circular dependencies where the dynamic pipeline app's own CI gets blocked by its own buggy provider.
5. Inspecting **View the configuration** on the run page whenever Bitbucket shows generated/transformed configs.

**You do not need Dynamic Pipelines** for the import or parent/child examples in this lesson. Consider it only when controlled runtime config transformation across the organization is genuinely needed.

## 13. Alternatives When Features Are Unavailable

### 13.1. Without Premium for Shared Configs

You can:

- Use **YAML anchors** inside `bitbucket-pipelines.yml` to avoid repeating steps locally.
- Maintain reviewed shell scripts in each repo, or publish scripts as **versioned packages**.
- Build signed/scanned **internal Docker images** containing standard toolchains and reference them by digest.
- Operate a Platform-managed **template generator** that opens reviewed PRs to update YAML across repos.
- Keep scripts in a monorepo where organizational architecture allows.

Trade-off: you lose native centralized YAML definition imports and must manage drift and upgrades explicitly. **Never pretend** YAML anchors work across repositories, because they do not.

### 13.2. When Child Pipelines Are Unavailable or Unsupported

You can:

- Use multiple **steps** or **stages** inside a single pipeline.
- Use **parallel steps** for independent jobs where supported.
- Structure an orchestrating script with clean logging and error propagation.
- Trigger multiple pipelines via API or an **approved** external orchestrator with correlation IDs, while **never calling that native parent/child**.
- For large CI needs, evaluate an orchestration platform with native DAG/cross-repo support if Bitbucket Cloud's current features do not fit.

### 13.3. When Artifact Passing Fails Expectations

Instead of forcing mismatched paths:

- Match exact declared artifact names and paths.
- Keep steps within the same pipeline when sharing workspace outputs locally.
- For large or long-lived artifacts, publish to a secure registry/object store with checksums and TTLs.
- For small metadata, pass **allowed output variables** instead of putting secrets into files.
- Never assume independent pipelines triggered via API automatically share artifacts; use explicit storage and identifiers.

## 14. Case Study: Standardizing CI for Checkout and Catalog

### 14.1. Scenario

Platform Engineering manages three repositories in workspace `acme-platform`:

```text
ci-standards    # Exports standard config, with owners and release tags
checkout-api    # Payments service code
catalog-api     # Catalog service code
```

Goals:

1. Both services share a versioned lint/unit-test definition.
2. Checkout also wants to **split its own quality checks** into a child pipeline.
3. Reviewers cannot merge PRs missing required CI evidence.
4. Never expose production secrets to repos/runners running untrusted code.
5. Support canary testing and rollback whenever CI standards change.

### 14.2. Workspace-Level Shared Design

Platform places `ci-standards/.bitbucket/shared-pipelines.yml`:

```yaml
export: true

definitions:
  pipelines:
    standard-node-checks:
      - step:
          name: Shared lint and unit tests
          image: node:22
          script:
            - npm ci
            - npm run lint
            - npm test
```

After reviewing and testing on compatible repos, they tag the exporter commit **`v1.2.0`**.

Each importing repository sets `definitions.imports` pointing to `ci-standards:v1.2.0:.bitbucket/shared-pipelines.yml` and imports `standard-node-checks@...`. This **versions** the CI standard without duplicating commands across repositories.

### 14.3. Splitting a Sub-Flow Inside Checkout

Independently of shared CI, Checkout defines a **custom child** to validate an artifact inside `checkout-api`:

```yaml
image: alpine:3.20

pipelines:
  custom:
    checkout-parent-demo:
      - step:
          name: Prepare input
          script:
            - echo "checkout-demo" > payload.txt
          artifacts:
            - payload.txt

      - step:
          name: Call checkout child
          type: pipeline
          custom: checkout-child-demo
          artifacts:
            upload:
              - payload.txt
            download:
              - result.txt

      - step:
          name: Verify child result
          script:
            - test -s result.txt
            - grep -q "OK" result.txt

    checkout-child-demo:
      - step:
          name: Validate input
          script:
            - test -s payload.txt
            - echo "OK" > result.txt
          artifacts:
            - result.txt
```

This example is intentionally **separate from shared imports** to demonstrate that the two features **do not depend on each other**. It is a CI demo, not a real deployment or security scan.

### 14.4. Side-by-Side Comparison

| Question | Shared configuration | Parent/Child |
| --- | --- | --- |
| Where does the definition live? | `ci-standards` repo, tag `v1.2.0` | `checkout-api`, same repo/root as parent |
| Does it spawn a child run? | **No**, not just from importing YAML | **Yes**, when parent reaches `type: pipeline` |
| Is same workspace enough? | Same workspace **plus Premium/export** | **Same repository**, feature must be supported |
| Whose secrets are used? | **Importer's** context, never exporter's secrets | Parent/child's own repo, still enforcing pass-through limits |
| Where is review needed? | Both exporter and importer | PR editing parent/child in the same repo |
| Which versions to record? | Export tag/commit + importer SHA | Parent/child commit SHA + both run IDs |
| Where to inspect failures? | Import source/definition and pipeline logs | Parent step and the child's run/logs |

### 14.5. Incident Scenario: Exporter Changes Base Image

On Day T1, Checkout passes CI with shared definition `v1.2.0` (Node `22`). On Day T2, Platform updates `main` in the exporter to a different image. If Checkout **imports tag `v1.2.0`**, CI does not automatically change images. If an importer tracks `ci-standards:main`, subsequent runs or whole-pipeline reruns can pick up the new config.

**Correct response:**

1. Check whether the importer pins a **branch or a tag**.
2. Verify the exporter SHA resolved for that build.
3. Compare the actual resolved image, scripts, services, and caches.
4. Read error logs and step results rather than assuming Checkout's app code broke.
5. Roll back the importer to the older tag if the CI standard update caused regressions.
6. Fix the exporter via PR and canary-test before rolling out widely.

### 14.6. Incident Scenario: Child Reports Pass Without Delivering the Report

Someone edits `artifacts.download` to `reports/result.txt` while the child only declares `result.txt`. Per documentation, unmatched artifacts can be **skipped silently without failing transfer**.

The parent step `test -s reports/result.txt` **fails**, preventing a missing-report false positive. Without that validation step, the parent could lack evidence even though the child ran differently than expected. Lesson: **match artifact names/paths exactly and validate on the consumer side**—never assume a file exists merely because it is listed.

## 15. Troubleshooting by Symptom

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `import` unsupported | Workspace lacks Premium or not Bitbucket Cloud | Verify Plan details, root config, and Share Pipelines docs. |
| Shared pipeline not found on import | Typo in import alias, pipeline name, or file path | Inspect `definitions.imports` and `definitions.pipelines` for exact match. |
| Cross-workspace import fails | Shared configs work only within one workspace | Keep exporter and importer in the same workspace or use an alternative. |
| Cross-repo import unreadable | Missing `export: true` or invalid tag/ref | Check root export flag, branch/tag, path, and permissions/config. |
| Same-repo import fails | File missing on running branch or name doesn't end in `pipelines.yml` | Check Git tree and exact filename. |
| Imported config uses wrong version | Tracked branch HEAD instead of pinned tag | Pin a tag, record exporter SHA and release notes. |
| Full pipeline rerun behaves differently | Re-imported updated config from exporter branch | Compare rerun timestamp, exporter ref, and resolved config/logs. |
| Single-step rerun keeps old behavior | Step rerun preserves original config | Documented Atlassian behavior; verify rerun type. |
| Job missing script located in exporter | Imports share YAML only, not exporter source files | Keep scripts in importer, versioned packages, or images. |
| Exporter variable unavailable | Secrets come from importer, never exporter | Define authorized variables in the importer with least privilege. |
| Custom shared config UI input ignored | Known limitation: exporter defaults are used | Review shared config docs; test or redesign. |
| Image/caches differ from importer expectations | Exporter global options/definitions take precedence | Inspect actual exporter image, services, and caches. |
| Child `could not be found` | Trigger `custom` name mismatches child name | Check `pipelines.custom` and exact casing. |
| `type: pipeline` rejected by validator | Feature unsupported or disallowed step properties present | Verify feature availability and Child pipeline step options. |
| Child does not receive input variable | Missing `input-variables` or value isn't pure `$NAME` | Pass explicitly; verify names and existing variables. |
| Parent reports unknown/secured variable | Attempted to pass secured or undefined variable | Never pass secrets; use scoped variables safely. |
| Child-trigger step skips `script` | `script` unsupported on `type: pipeline` | Move commands into normal steps inside the child. |
| Child reports "deployment steps not allowed" | Placed `deployment` inside a child | Move deployment steps to the parent with proper permissions. |
| Child invoking another child fails | One-level nesting limit | Move orchestration to the parent; do not nest deeper. |
| Child succeeds yet parent lacks report | Wrong `artifacts.download` name/path or child didn't export | Verify exact artifact matching, `test -s`, and logs. |
| Parent/child show unexpected SHA | Looking at wrong run/trigger or metadata | Confirm same repository/commit and actual run IDs. |
| Child fails and parent stops | Parent waits and reflects child status | Inspect child logs/steps; never bypass with `echo "pass"`. |
| Parent stopped and child also stopped | Linked cancellation behavior | Check who stopped the run, retry policies, and impact. |
| Parallel children contend for resources | Concurrent jobs sharing runners or services | Reduce concurrency, isolate resources, ensure idempotency. |
| Build green yet merge still blocked | Missing required approvals, merge checks, or stale SHA | Inspect PR, branch restrictions, and pipeline statuses. |
| Child tries to use unavailable runner | Runner offline or `runs-on` label mismatch | Check runner status, labels, and quotas. |
| Webhook triggers infinite loop | Duplicate push/PR handling without deduplication | Verify HMAC, idempotency, and release orchestration. |

### 15.1. Layered Diagnostic Order

1. **Product/plan:** Bitbucket Cloud? Premium enabled for shared imports? Parent/Child supported in workspace?
2. **Repository/branch:** Running on the right repo and commit containing the expected YAML?
3. **Names and paths:** Import alias/file/tag valid? `custom` child exact match?
4. **Permissions:** Exporter/importer in same workspace, `export: true` set when needed, variables/tokens scoped properly?
5. **Configuration:** Resolved images, services, caches, and scripts verified?
6. **Runtime:** Do parent and child share the same SHA; what are both run IDs/statuses; was any run stopped/failed?
7. **Data:** Were input variables forwarded and artifact names/paths matched?
8. **Security:** Any misplaced secrets or untrusted runners/branches?
9. **Policy:** Do statuses satisfy merge checks and deployment permissions?
10. **Postmortem:** Record root cause, fix, run links, versions, and regression tests.

### 15.2. Safe Remediation Sequence

- Test in a **sandbox repository** or canary importer.
- Change one variable at a time: alias/tag, child name, artifact path, or input variable.
- Retest on an explicit commit; distinguish whole-pipeline reruns from single-step reruns.
- Compare logs and metadata across exporter/importer or parent/child.
- Never delete run history or paste credentials into tickets.
- Merge only reviewed and tested changes; update runbooks for affected repos.

## 16. Hands-On Lab: Building a Shared Config and Child Pipeline

**Learning context:** Bitbucket Cloud sandbox workspace `devops-lab` with repo `service-demo` and, if Premium is available, `ci-standards-demo`. Appropriate permissions to create branches/PRs and run Pipelines. Never use production secrets, live deployments, or sensitive internal runners. **If Premium or child pipelines are unavailable, complete in simulation mode using the fallback patterns without bypassing plan limits.**

### Part A — YAML Anchors (Independent of Shared Imports)

1. Create a lab branch from `main` per team policy.
2. Write `bitbucket-pipelines.yml` with anchor `&base-check` running harmless `echo` and `test` commands.
3. Reference `*base-check` under two pipeline start conditions or custom definitions per schema.
4. Verify indentation/YAML, open a PR for review, and note which flows are affected by edits.
5. Once authorized, run the pipeline and record **commit SHA + run ID + logs**.
6. Explain why this is **not a child pipeline**.

### Part B — Same-Repo Shared Configuration (If Premium)

1. In `service-demo`, create `.bitbucket/shared-pipelines.yml` containing `definitions.pipelines.demo-check`.
2. In the root file, declare `definitions.imports.local-shared` pointing to that file.
3. Under `pipelines.custom`, add a pipeline importing `demo-check@local-shared`.
4. Note why **`export: true` is unnecessary** when not sharing across repositories.
5. Run the custom pipeline in the sandbox if permitted and verify logs show the imported step ran.
6. Edit an `echo` line in the shared file via PR and rerun to observe the updated commit/config.

### Part C — Cross-Repo Shared Config (If Premium)

1. In `ci-standards-demo`, create an export YAML with `export: true` and `definitions.pipelines.standard-demo`.
2. Create a controlled demo Git tag such as `v0.1.0`.
3. In `service-demo`, add `definitions.imports` pointing to `ci-standards-demo:v0.1.0:.bitbucket/shared-pipelines.yml`.
4. Use `import: standard-demo@...` in a custom pipeline and open a PR for review.
5. When permitted, run and verify the script executes **in `service-demo`**, without cloning source from `ci-standards-demo`.
6. Record the exporter ref, SHA/tag, importer SHA, and run ID.
7. Discuss why **branch HEAD** can cause unexpected changes during whole-pipeline reruns.

### Part D — Parent/Child in the Same Repository (When Supported)

1. Add `parent-demo` and `child-demo` under `pipelines.custom` in `service-demo`.
2. Parent creates `input.txt` and declares it as an artifact.
3. Add a `type: pipeline` step with `custom: child-demo` passing `input-variables.TEST_LEVEL`.
4. Declare `artifacts.upload: input.txt` and `artifacts.download: report.txt`.
5. Child checks the input, writes `report.txt`, and declares `artifacts: - report.txt`.
6. Parent verifies `test -s report.txt`.
7. Run the **parent** from Pipelines; open both parent and child runs and record SHAs and statuses.
8. Simulate a mismatched artifact path and explain why parent validation is essential.
9. Never place `deployment` in the child; if demonstrating a hypothetical deployment, keep it on a parent step after gates.

### Part E — Combined Design and Security Questions

Answer:

1. If the exporter repo contains `scan.sh`, will it automatically appear in the importer?
2. Can the importer use secrets stored in the exporter? Why or why not?
3. If tag `v0.1.0` is replaced with `main`, how does versioning behavior change?
4. Can `type: pipeline` invoke a child in another repository?
5. Can a parent's secured variable be passed via `input-variables`?
6. Are artifacts guaranteed to transfer if names/paths do not match?
7. Why do shared YAML and parent/child configurations require peer review and merge checks?
8. If CI is green on commit A and the PR pushes commit B, can you merge based on A?
9. If your workspace lacks these features, which permitted alternatives are appropriate?

### Acceptance Criteria

| Criterion | Passing evidence |
| --- | --- |
| **Mechanism distinction** | Accurately distinguishes anchors, imports, parent/child, and Dynamic Pipelines. |
| **Prerequisite checks** | Knows Premium requirement for sharing; verifies child support and permissions. |
| **Shared same-repo** | Correct shared file, `definitions.imports`, and `pipeline@source`. |
| **Cross-repo sharing** | Proper `export: true`, same workspace, and ref/tag when available. |
| **Version control** | Knows branch HEAD vs. tag and whole rerun vs. step rerun. |
| **Child pipeline** | Valid `type: pipeline` and `custom`, same repo/SHA, no deployment in child. |
| **Inputs/artifacts** | Explicit variable passing, exact file paths, no secured secrets forwarded. |
| **Traceability** | Records run IDs, source SHAs, config refs, statuses, and real reports. |
| **Security** | No hardcoded tokens or bypassing reviewer/runner/deployment controls. |
| **Reporting honesty** | Unexecuted examples marked simulated; never claims unverified PASS. |

## 17. Pre-Production Checklist

### 17.1. For Shared Configurations

- [ ] Workspace has **Bitbucket Cloud Premium** and the feature is active?
- [ ] Exporter and importer live in the **same workspace**?
- [ ] Exporting repo has owners, reviewers, and branch/tag protections?
- [ ] Imported file has the right path, suffix, and `definitions.pipelines`?
- [ ] For cross-repo/cross-ref, is `export: true` placed at root?
- [ ] Are secrets kept completely out of `export: true` files?
- [ ] Do pipeline names and import aliases match **exactly**?
- [ ] Chosen between **controlled tags** vs. branch HEAD with full awareness of impact?
- [ ] Know how to roll back config by reverting to a prior tag?
- [ ] Verified actual images, caches, services, and scripts coming from the exporter?
- [ ] Confirmed importer has required scripts/dependencies without assuming exporter source is cloned?
- [ ] Importer secrets follow least privilege and cannot be overridden by ordinary variables?
- [ ] If using custom runtime inputs, verified variable pass-through limitations?
- [ ] Maintained a consumer inventory and canary plan before changing shared CI standards?

### 17.2. For Parent/Child

- [ ] Feature supported on current workspace and runtime?
- [ ] Parent and child reside in the **same repository** and revision?
- [ ] Child defined under `pipelines.custom` with exact name?
- [ ] Trigger step declares `type: pipeline` and `custom`, with **no `script` or `image` on the trigger**?
- [ ] No child invokes another child (1-level limit)?
- [ ] No deployment step/stage inside any child?
- [ ] `input-variables` follow valid names and count limits with no secured variables?
- [ ] Uploaded/downloaded artifacts match declared artifact names/paths?
- [ ] Consuming steps use `test -f`/`test -s` to catch missing files?
- [ ] Parallel children do not contend for shared resources or cause duplicate side effects?
- [ ] Measured build minutes, runner labels, concurrency, and timeouts?
- [ ] Parent and child logs and run IDs preserved for auditing?
- [ ] CI gates, PR approvals, and deployment permissions remain enforced?
- [ ] If a child fails or stops, does the parent fail properly instead of ignoring it?

### 17.3. Post-Run Verification

- [ ] Recorded **source commit SHA** and importer/exporter versions?
- [ ] Confirmed run status reflects actual execution, not just valid YAML parsing?
- [ ] Required tests and scans actually ran and emitted reports?
- [ ] Checked whether the run was a **whole rerun** or **single-step rerun** before comparing configs?
- [ ] No logs or artifacts contain tokens or PII?
- [ ] For releases, verified artifacts deploy from the parent to the intended environment?
- [ ] Assigned owners ready to fix and roll back if shared config impacts multiple repos?

## 18. Self-Check Questions

**1. How does a shared pipeline configuration differ from a child pipeline?**  
Shared configurations **reuse YAML definitions**. A child pipeline is **a nested run invoked by a parent at runtime**, with its own status, input/output boundaries, and limits.

**2. Which plan is required to share configs across repositories?**  
Per Atlassian Bitbucket Cloud, **Premium**, and repositories must belong to the **same workspace**.

**3. Without Premium, how do you deduplicate two steps in one file?**  
Use YAML **anchors (`&name`)**, **aliases (`*name`)**, and `<<:` overrides where appropriate.

**4. Which root key must a YAML file include when exporting to other repositories?**  
`export: true`, with shareable pipelines declared under `definitions.pipelines`.

**5. When importing a shared file within the same repo and same ref, is `export: true` mandatory?**  
No; documentation requires `export: true` for cross-repo sharing or cross-ref repo/ref imports.

**6. What is the syntax to invoke a shared pipeline via its declared alias?**  
`import: <pipeline-name>@<import-source-name>`.

**7. When importing another repo's `bitbucket-pipelines.yml`, how is the import source written?**  
`repo-slug:branch-or-tag`; for another file, append `:file-path`.

**8. How does importing branch `main` differ from tag `v1.2.0`?**  
A branch resolves the exporter's **current HEAD** at import time; a tag points to a specific commit and stays immutable if protected.

**9. Are rerunning the whole pipeline and rerunning one step identical for imported configs?**  
No. Whole rerun **re-imports** config from the ref; single-step rerun **keeps the initial step config**.

**10. Do the exporter repository's secrets automatically transfer to the importer?**  
No. Imported pipelines use variables/secrets from the **importing repository** under authorized contexts, never borrowing exporter secrets.

**11. If exported YAML runs `./scripts/scan.sh`, does Bitbucket copy that script from the exporter?**  
No. Shared configs share **YAML**, not source files from the exporting repository.

**12. How many import sources can one YAML file declare per documentation?**  
Up to **50**.

**13. Which step in a parent triggers a child?**  
A `- step:` containing `type: pipeline` and `custom: <child-name>`.

**14. Where must a child pipeline be defined?**  
Under `pipelines.custom` in the **same repository** as the parent.

**15. Which Git revision does a child execute on?**  
**The exact same commit as the parent.** It cannot target arbitrary branches in other repos.

**16. Does the parent advance before the child finishes?**  
Not by default: the parent **waits**, and the parent step reflects the child's status.

**17. Can a child call a grandchild?**  
No. Documentation enforces a **one-level parent → child limit**.

**18. Can a child pipeline contain `deployment: production`?**  
No. Deployment steps/stages belong in the **parent** with proper environment permissions and policies.

**19. How are parameters passed from parent to child?**  
Via the `input-variables` mapping on the `type: pipeline` step, up to **20** entries with valid variable names.

**20. Why can't you pass `$PRODUCTION_TOKEN` through `input-variables`?**  
Because **secured variables are prohibited** in `input-variables`; manage secrets via scoped contexts and permissions without trying to bypass the restriction.

**21. What does `artifacts.upload` on a trigger step mean?**  
Selects existing artifacts from the **parent to pass into the child**, rather than creating files.

**22. What does `artifacts.download` on a trigger step mean?**  
Selects artifacts **produced by the child** to return to the parent upon child success.

**23. Why check file existence after a child runs even when `download` is configured?**  
Because mismatched artifact names/paths may be **skipped silently without failing transfer**; the parent must verify actual file presence.

**24. Can two children run in parallel?**  
Yes, by placing child-trigger steps inside `parallel` where supported; the parent waits for all branches.

**25. What is the maximum number of `type: pipeline` steps per pipeline?**  
Per Parent/Child Pipelines docs, **20**.

**26. Where should `image` and `runs-on` go when using a child?**  
Inside the **child's actual execution steps**, not on the parent's `type: pipeline` trigger step.

**27. If a child fails yet the parent unexpectedly reports "passed," what should you inspect?**  
Verify whether the step actually declared `type: pipeline`, waited on the child, and propagated real status—never trust a fake "OK" log.

**28. Is Dynamic Pipelines the same as shared pipelines?**  
No. Dynamic Pipelines uses **Forge** to transform configurations at runtime and is a separate Premium feature.

**29. Does merging a PR prove a shared or parent–child workflow was tested for production?**  
No. Independently tie CI runs to SHAs/steps, policies, artifacts, and deployment environments.

**30. When an import fails or a child won't run, what do you check first?**  
Verify **plan/feature availability**, repo/branch/SHA, paths/aliases/child names, and logs. Never broaden permissions or bypass merge checks just to "get it working."

## References

1. [Share Pipelines Configurations — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/share-pipelines-configurations/) — **Premium**; `definitions.imports`, `export: true`, same repo/workspace, import ref/tag, permissions, and rerun rules.
2. [Parent/Child pipelines — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/parent-child-pipelines/) — parent/child mechanics, `type: pipeline`, same commit, variable/artifact passing, parallel execution, limits, and failure handling.
3. [Child pipeline step options — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/child-pipeline-step-options/) — `custom`, `input-variables`, `artifacts.upload/download`, and unsupported properties on trigger steps.
4. [YAML anchors — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/yaml-anchors/) — `&anchor`, `*alias`, `<<:` to eliminate duplication in one YAML file.
5. [Dynamic pipelines — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-pipelines/) — Forge, runtime pipeline config transformation, and workspace scope.
6. [Bitbucket Pipelines configuration reference — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/) — reference for pipeline, definitions, step, parallel, artifact, and stage options.
7. [How to share a script across multiple repositories — Atlassian KB](https://support.atlassian.com/bitbucket-cloud/kb/how-to-share-a-script-across-multiple-repositories-using-the-shared-pipelines-feature-in-bitbucket-pipelines/) — limitation that **only YAML is shared**, not source scripts in the exporter repo.
8. [Variables and secrets — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — repository/workspace/deployment variables and secret controls.
9. [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — merge check mechanics for pull requests.
10. [Bitbucket Cloud Runners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/runners/) — running steps on team-managed runners, labels, and privilege scopes.

## Summary

To avoid duplicating YAML on Bitbucket Cloud, use **YAML anchors** for reusing steps within a single file, and **shared pipeline configurations** (`definitions.pipelines`, `definitions.imports`, and `export: true` when needed) to share definitions within **the same workspace** on **Premium**. When importing across repositories, **pin release tags** for stability, remember that only **YAML** is shared, and expect secrets to come from the **importing repository**. To decompose workflows into modular execution units, use **parent/child** where supported: the parent declares `type: pipeline` calling a `pipelines.custom` child **in the same repo on the same commit**. Pass inputs explicitly via `input-variables`, transfer files via `artifacts.upload/download`, **never forward secured variables**, **never nest multiple child tiers**, and **never place deployments inside a child**. Every advanced setup must remain backed by code reviews, merge checks, runner/secret controls, version pinning, and traceability across **run IDs, commit SHAs, artifacts, and logs** so teams can **reuse configurations, orchestrate checks, and manage DevOps releases safely and traceably**.
