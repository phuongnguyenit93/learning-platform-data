# Reusing Configuration with YAML Anchors, Definitions, and Pipes

## 1. Lesson Objectives

In Bitbucket Cloud, the `bitbucket-pipelines.yml` file at the repository root defines how builds, tests, packaging, and integration steps execute across Git development, pull requests (PRs), and releases. When a project has many branches, pipeline types, or environments, copying an entire step block into every section creates configurations that are **verbose, prone to drift, hard to review, and error-prone for security**.

This lesson belongs to the **Advanced Pipelines** chapter of the Bitbucket Cloud collaboration module. After completing it, learners will be able to:

- Explain **YAML anchors (`&`)**, **aliases (`*`)**, and **merge keys (`<<:`)** in pipeline configurations.
- Create reusable steps using `definitions.steps` and safely override selected step properties when invoking them.
- Declare `definitions.caches` and `definitions.services` for consistent use across multiple steps.
- Distinguish **anchor/alias**, **definitions**, and **pipe**, and understand each mechanism's reuse scope.
- Use a **Bitbucket Pipe** inside `script` to invoke a prebuilt integration with safe input variables.
- Separate build/test from notifications or deployments; understand why steps run in isolated environments and artifacts must be passed explicitly.
- Spot YAML syntax errors, accidental `script` overrides, missing pipe variables, wrong cache paths, and unpinned pipe versions.
- Design appropriate PR reviews, merge checks, and secret management when reusing pipelines across branches.
- Recognize when to consider **Step config** or **shared Pipelines configurations** instead of copying configurations across multiple repositories.

> **Scope:** Bitbucket **Cloud Pipelines**. Examples illustrate a Java/Maven project; you can adapt them to Gradle, Node.js, or other toolchains by updating the image, commands, and caches. Workspace/repository names, endpoints, and secrets are hypothetical. Do not include live deployment pipes or production credentials in practice exercises without authorization.

## 2. Why Reuse Configuration?

Suppose repository `api-service` has three CI flows:

1. **Pull request**: verify compilation, unit tests, and packaging before review.
2. **develop**: run the same verification suite on the integration branch.
3. **main**: run the same verification, then notify operations or trigger an approved release step.

If you duplicate the `image`, `caches`, `script`, and `artifacts` blocks in all three places, updating the Maven/JDK version or changing a test flag in one branch while forgetting another breaks CI consistency.

```text
                        bitbucket-pipelines.yml
                                  |
                    +-------------+-------------+
                    |                           |
              definitions                   pipelines
                    |                           |
             +------+------+         +----------+----------+
             |             |         |          |          |
          caches         steps      PR       develop      main
             |             |         |          |          |
         maven-deps    &verify ---- *verify --- *verify --- *verify
                           |
                       Image / script
                       Cache / artifacts

           Pipes (inside a step's script)
                    |
       Packaged actions: notifications, uploads,
       deployments, integrations with external services
```

Good reuse provides **a single source of truth for identical logic** while keeping differences across flows explicit. Avoid over-abstracting to the point where reviewers cannot tell which commands a pipeline will actually execute.

## 3. Comparing the Three Core Mechanisms

| Mechanism | Nature | Typical scope | Example |
| --- | --- | --- | --- |
| **YAML anchor and alias** | YAML syntax feature that names and references **a YAML fragment** | Within the same `bitbucket-pipelines.yml` document | `&verify`, `*verify` |
| **`definitions`** | Official Bitbucket configuration block holding shareable declarations | Top-level inside the pipeline config | `definitions.steps`, `definitions.caches`, `definitions.services` |
| **Pipe** | Packaged container integration called from `script` | Inside a single pipeline execution step | `pipe: atlassian/slack-notify:2.0.0` |

**They complement rather than replace one another:** You can declare a prebuilt step in `definitions.steps`, attach an anchor to reuse it across multiple pipelines, and invoke a pipe inside that step's `script`.

Things that **do not happen automatically**:

- Anchors do not create environment variables or protect secrets.
- `definitions.steps` does not execute a step on its own; it must be referenced under `pipelines`.
- `definitions.caches` does not enable caching automatically; steps must list `caches`.
- `definitions.services` does not start a database automatically; steps must list `services`.
- A pipe is not a full pipeline, does not replace PR approvals/merge checks, and does not automatically grant access to production resources.

## 4. YAML Anchors, Aliases, and Merge Keys

### 4.1. Anchor `&name` and Alias `*name`

In YAML, `&` assigns a name to a data block and `*` reuses it. Bitbucket lets you place anchors on step definitions so multiple branches share the same configuration.

Complete example, assuming the repository contains `pom.xml`:

```yaml
image: maven:3.9-eclipse-temurin-21

definitions:
  steps:
    - step: &build-test
        name: Build and test
        caches:
          - maven
        script:
          - java -version
          - mvn -B -ntp clean verify

pipelines:
  branches:
    develop:
      - step: *build-test
    main:
      - step: *build-test
```

When `develop` or `main` is pushed, both flows execute the identical commands and cache rather than drifting copies. Naming a step in `definitions.steps` only **declares** it; it does not run until referenced.

Per Atlassian guidance, anchor/alias names **must not contain** `[`, `]`, `{`, `}`, or commas `,`. Choose short, descriptive names such as `&build-test`, `&security-scan`, or `&publish-report` instead of vague names like `&step1`.

### 4.2. Overriding Selected Fields with `<<:`

If you want the pipeline on `main` to display a distinct step name while running the exact same script:

```yaml
image: maven:3.9-eclipse-temurin-21

definitions:
  steps:
    - step: &build-test
        name: Build and test
        caches:
          - maven
        script:
          - mvn -B -ntp clean verify

pipelines:
  branches:
    develop:
      - step: *build-test
    main:
      - step:
          <<: *build-test
          name: Verify main before release
```

On `main`, `<<: *build-test` merges the fields from the base step into the new mapping, and `name` overrides the step name at the call site. `script` and `caches` are inherited intact.

**Common misconception:** `<<:` operates on **mappings**, not by "appending commands" to a list. If you specify a new `script`, **the base step's `script` list is completely replaced**.

### 4.3. Overriding `script` Replaces the Entire List

Example:

```yaml
definitions:
  steps:
    - step: &verify
        name: Verify
        script:
          - mvn -B test
          - mvn -B verify

pipelines:
  branches:
    main:
      - step:
          <<: *verify
          script:
            - echo "Only this command runs"
```

On `main`, neither `mvn test` nor `mvn verify` runs anymore: the new list replaces the original list. This is a dangerous bug if an author thinks `echo` is "appended" at the end.

Safer alternatives:

- To change the **step name** or `deployment`, use `<<:` without touching `script`.
- To add an action after tests, add a **subsequent step** or define a separate step with its complete script.
- To share multi-line logic without merge pitfalls, place the shared logic in a **reviewed, version-controlled script** in the repository and invoke it from each step instead of abusing YAML merges on lists.
- Whenever overrides are used, reviewers must inspect the **resolved effective configuration** to confirm tests and scans were not dropped.

### 4.4. YAML Rules to Follow

- Indent with spaces; **never use tabs**.
- An anchor must be defined before its alias is referenced in the same document.
- `- step: *verify` reuses the exact step mapping; `- step: <<: *verify` expands the mapping so fields can be overridden.
- A YAML anchor is **not** a shell environment variable; `&verify` has nothing to do with `$VERIFY`.
- Never put duplicate keys in the same mapping expecting YAML to merge them.
- Validate with Bitbucket Pipelines' YAML validator; valid YAML syntax alone does not guarantee valid Pipelines schema or runtime behavior.

## 5. `definitions.steps`: An In-File Step Library

### 5.1. Declaring Steps Once

`definitions.steps` holds a list of reusable steps. Each entry typically has `step: &anchor` plus step attributes such as `name`, `image`, `caches`, `services`, `script`, and `artifacts`.

```yaml
definitions:
  steps:
    - step: &unit-tests
        name: Unit tests
        image: maven:3.9-eclipse-temurin-21
        caches:
          - maven
        script:
          - mvn -B -ntp test

    - step: &package
        name: Package
        image: maven:3.9-eclipse-temurin-21
        caches:
          - maven
        script:
          - mvn -B -ntp package
        artifacts:
          - "target/*.jar"

pipelines:
  branches:
    develop:
      - step: *unit-tests
      - step: *package
    main:
      - step: *unit-tests
      - step: *package
```

In this example, `package` may run tests a second time per the Maven lifecycle because `mvn package` includes the test phase unless skipped. If the goal is running tests only once, design a `clean verify` step that builds the JAR and passes the **artifact** to the next step rather than rebuilding from scratch.

### 5.2. Reuse Does Not Mean Sharing a Filesystem

Consecutive steps run in **separate container environments**. Files built in the first step **do not automatically appear in the next step** unless transferred via `artifacts` under Bitbucket rules.

```yaml
image: maven:3.9-eclipse-temurin-21

definitions:
  steps:
    - step: &build
        name: Build once
        caches:
          - maven
        script:
          - mvn -B -ntp clean verify
        artifacts:
          - "target/*.jar"
    - step: &inspect
        name: Inspect JAR artifact
        script:
          - ls -la target
          - test -n "$(find target -maxdepth 1 -name '*.jar' -print -quit)"

pipelines:
  branches:
    main:
      - step: *build
      - step: *inspect
```

This demonstration assumes a Maven project producing a JAR in `target/`. For multi-module builds or Gradle, adjust artifact paths accordingly. Caches exist to speed up dependency downloads, **not** to replace `artifacts` when passing build outputs across steps.

### 5.3. Meaningful Names Beat Sequence Numbers

Instead of `&step-1` and `&step-2`, use names like `&compile-test`, `&scan-dependencies`, or `&notify-success`. When logic changes, you can search all occurrences of the anchor in the file and determine blast radius before merging.

Never reuse a deployment step holding production secrets across every branch merely to avoid repeating YAML. **Environment privilege boundaries** matter far more than shortening configuration files.

## 6. `definitions.caches`: Reusing Dependency Caches

### 6.1. Pre-Defined Caches

Bitbucket provides built-in caches such as `maven`, `gradle`, `node`, and others. Inside a step:

```yaml
caches:
  - maven
```

The `maven` cache stores dependencies at the standard path `~/.m2/repository`, while `gradle` maps to `~/.gradle/caches`. Caches can be purged, empty on the first run, or expired. **Builds must still succeed when the cache is empty.**

### 6.2. Custom Caches in `definitions.caches`

When you want a custom cache keyed by specific project files:

```yaml
definitions:
  caches:
    maven-deps:
      key:
        files:
          - pom.xml
      path: ~/.m2/repository

  steps:
    - step: &verify
        name: Verify Maven
        image: maven:3.9-eclipse-temurin-21
        caches:
          - maven-deps
        script:
          - mvn -B -ntp clean verify

pipelines:
  default:
    - step: *verify
```

Where:

- `maven-deps` is the team-chosen cache name.
- `path` specifies the directory holding dependencies.
- `key.files` ties the cache key to the contents of the listed files; editing `pom.xml` produces a new cache key.
- The step **must** declare `caches: - maven-deps`; merely defining it under `definitions` does not activate it.

**Multi-module projects:** if dependency updates occur in submodule `pom.xml` files, adjust the key file list or pattern per cache documentation. Listing only the root `pom.xml` may miss dependency changes in submodules.

Never store registry tokens or private Maven settings containing passwords in caches or artifacts. Caches are a performance optimization, not a secret store.

## 7. `definitions.services`: Shared Services for Integration Tests

When steps require PostgreSQL, Redis, or a test database, declare the service container once and reference it from the relevant steps.

The example below uses **non-sensitive test data** with the password drawn from secured variable `CI_DB_PASSWORD`:

```yaml
image: maven:3.9-eclipse-temurin-21

definitions:
  services:
    postgres-test:
      image: postgres:16
      variables:
        POSTGRES_DB: app_test
        POSTGRES_USER: test_user
        POSTGRES_PASSWORD: $CI_DB_PASSWORD

  steps:
    - step: &integration-tests
        name: Integration tests
        services:
          - postgres-test
        caches:
          - maven
        script:
          - mvn -B -ntp verify

pipelines:
  branches:
    develop:
      - step: *integration-tests
```

How to read this:

1. `definitions.services.postgres-test` defines how to launch the service container.
2. `services: - postgres-test` inside the step **actually starts** the service for that step.
3. The build step connects to the test database over host/port per Pipelines service networking and application config.
4. The service lives strictly for the **step**, not as a production database or persistent storage.
5. Integration tests only execute if the Maven project configures the appropriate plugins/profiles and DB connection; naming a step `Integration tests` does not run them by itself.

**Operations:** Verify PostgreSQL image compatibility, step/service memory allocations, and database readiness before running tests. Advanced setups need bounded health checks/wait loops—never point pipelines at a production DB just to "reuse" existing real data.

## 8. Integrated Example: Anchors, Definitions, and Branches/PRs

Here is a **complete** configuration for a Maven project with `pom.xml` at the repository root. The goal is reusing the exact same test step for PRs, `develop`, and `main`, using a custom cache, while only `main` proceeds to a dedicated notification step.

```yaml
image: maven:3.9-eclipse-temurin-21

definitions:
  caches:
    maven-deps:
      key:
        files:
          - pom.xml
      path: ~/.m2/repository

  steps:
    - step: &verify-java
        name: Verify Java
        caches:
          - maven-deps
        script:
          - java -version
          - mvn -version
          - mvn -B -ntp clean verify
        artifacts:
          - "target/*.jar"
          - "target/surefire-reports/**"

    - step: &summarize
        name: Summarize successful build
        script:
          - echo "Java verification completed"
          - echo "Commit $BITBUCKET_COMMIT"

pipelines:
  pull-requests:
    "**":
      - step: *verify-java

  branches:
    develop:
      - step: *verify-java

    main:
      - step:
          <<: *verify-java
          name: Verify main
      - step: *summarize
```

### 8.1. What Is Reused?

| Component | Where defined? | Where reused? |
| --- | --- | --- |
| `maven-deps` | `definitions.caches` | Step `&verify-java` |
| `&verify-java` | `definitions.steps` | PR, `develop`, `main` |
| `<<: *verify-java` | `branches.main` | Overrides `name`, keeps script/cache/artifacts |
| `&summarize` | `definitions.steps` | After build on `main` |
| `BITBUCKET_COMMIT` | Built-in Pipelines variable | Prints commit SHA in logs |

These flows **perform no deployments** and send no data to external services. When replacing `&summarize` with a pipe or deployment command, review permissions and environment variables carefully.

### 8.2. Duplicate Pipeline Warning

A commit on a source branch with an open PR can trigger both a **PR pipeline** and a `branches`/`default` pipeline if triggers overlap. When designing CI:

- Review trigger diagrams before adding `pull-requests`.
- Avoid running identical tests twice unless separate evidence is needed.
- Never remove a job required by merge checks purely to save build minutes.
- Distinguish pipelines running on unmerged source commits from tasks running after merging into `main`.
- Ensure fork PRs and special workflows align with Bitbucket Cloud limitations.

## 9. Pipes: Packaging Integrations Instead of Long Scripts

### 9.1. What Is a Pipe?

A **Pipe** packages common integration tasks into a **Docker container**—such as sending notifications, publishing artifacts, deploying to target platforms, or running code-quality scanners. Instead of installing CLIs and crafting raw HTTP calls, you reference a published pipe and supply its required `variables`.

Example:

```yaml
pipelines:
  custom:
    notify-demo:
      - step:
          name: Send approved Slack notification
          script:
            - pipe: atlassian/slack-notify:2.0.0
              variables:
                WEBHOOK_URL: $SLACK_WEBHOOK_URL
                MESSAGE: "Bitbucket Pipelines demonstration completed"
```

This is a **syntax reference example** from a pipe version used in Atlassian support docs, **not a guarantee that it is the latest version** at deployment time. Before real use, open the pipe's README/repository, pick a **specific maintained version**, and verify its required `variables`.

To test this configuration live, you need an organization-approved Slack Incoming Webhook and `SLACK_WEBHOOK_URL` stored as a **secured repository/deployment variable**. Without a live integration, **you do not need to run the pipe** during practice; you can validate the YAML structure without making outbound requests.

### 9.2. Distinguishing a Pipe from Shell Commands in `script`

```yaml
script:
  - echo "Checking build output"
  - pipe: atlassian/slack-notify:2.0.0
    variables:
      WEBHOOK_URL: $SLACK_WEBHOOK_URL
      MESSAGE: "Build completed"
```

- `echo` is a **shell command** inside the build step container.
- `pipe` is a **configuration object** executed by Bitbucket Pipelines' Pipe runner.
- `variables` are inputs passed to that pipe, not global variable definitions.
- Pipes still run inside the step's privilege context, requiring review of images, network access, Docker service usage, and secret policies.
- A step can mix shell commands and multiple pipes sequentially inside `script`.

**Do not write** `pipe: ...` as a plain shell string, and do not place `pipe` directly under `pipelines.branches.main` as a sibling of `step`: pipes belong inside `script` or officially permitted locations such as `after-script`.

### 9.3. Choosing Pipes from Trusted Sources

Before adopting a pipe:

1. Check the [Bitbucket Pipes catalog](https://bitbucket.org/product/features/pipelines/integrations) or relevant Integrations documentation.
2. Verify the **publisher** and the pipe's source repository.
3. Read its README for version requirements, mandatory variables, and optional inputs.
4. Inspect what the pipe does: what data it sends, which APIs it calls, and which permissions it needs.
5. Evaluate trustworthiness, maintenance cadence, and third-party dependencies.
6. **Pin a specific vetted version**; avoid `:latest` in production flows requiring reproducibility.
7. Supply secrets via secured variables or secret providers rather than embedding credentials in YAML.
8. Test in a lab repo/environment before granting production privileges.

Never treat "published by Atlassian or a third party" as an automatic security guarantee. A pipe executes code in a container and can read information granted to the step; audit it like any other CI dependency.

## 10. Combining Pipes with Reusable Steps

A step **containing a pipe in its script** can also be saved as an anchor:

```yaml
definitions:
  steps:
    - step: &notify-success
        name: Notify after successful verification
        script:
          - pipe: atlassian/slack-notify:2.0.0
            variables:
              WEBHOOK_URL: $SLACK_WEBHOOK_URL
              MESSAGE: "Main branch verification succeeded"

pipelines:
  branches:
    main:
      - step:
          name: Verify
          image: maven:3.9-eclipse-temurin-21
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
      - step: *notify-success
```

**Important behavior:** In default sequential execution, if `Verify` fails, the subsequent `notify-success` step **does not run** as a failure alert. Therefore:

- Use a subsequent step when notifications should fire **only after a passing build**.
- To notify even upon failure, study `after-script` and step status variables per current docs; still verify exit behavior and secret exposure.
- When firing multiple notifications from one step, check whether a pipe duplicates Bitbucket's built-in Slack integration.
- If a notification pipe errors out, the step itself can fail due to notification failure rather than a build bug; decide explicitly whether notification should be a mandatory CI gate.

Here, **reuse** means the pipe call, `WEBHOOK_URL` reference, and message template live in one place in YAML. **It does not** make secrets available across every branch or PR: variable scopes and security policies still govern access.

## 11. Environment Variables, Secrets, and Parse-Time vs. Runtime Differences

### 11.1. Never Store Secrets in YAML

Bitbucket Pipelines supports multiple variable tiers:

- **Workspace variables:** shared across the workspace; broad blast radius requiring careful review.
- **Repository variables:** scoped to a single repository; common for repo-level integration credentials.
- **Deployment variables:** scoped to specific environments such as staging or production.
- **Pipeline variables:** supplied for an individual run via supported mechanisms.

Per Atlassian guidance, when names collide, precedence follows: **Pipeline → Deployment → Repository → Workspace**. Verify which value takes effect, especially when a pipe reads `$API_TOKEN` across multiple environments.

For secrets:

- Store as **secured variables** or via an approved secret manager.
- Never print full `env` or enable `set -x` in commands touching secrets.
- Never commit secrets into `bitbucket-pipelines.yml`, scripts, configs, or test artifacts.
- Never place secrets in pipe messages, URL query strings, or artifact files.
- Prevent untrusted PR code from running with production deployment permissions or privileged tokens.

### 11.2. Three Commonly Confused Concepts

| Syntax | Who processes it? | Purpose |
| --- | --- | --- |
| `&verify` / `*verify` / `<<:` | **YAML parser** | Reuse or override YAML structure. |
| `$VARIABLE` in `script` or pipe `variables` | **Execution shell or pipe runtime** | Pass runtime values, often secrets. |
| Bitbucket `YAML templating` | **Parse-time preprocessor** per supported syntax and variable types | Substitute config values before YAML parsing; distinct from shell variables. |

Do not try to store access tokens in YAML anchors, and do not expect `$VAR` to dynamically construct YAML keys/steps everywhere. For dynamic configuration, inspect official **YAML templating** docs, check supported fields and allowed variable types; **secured variables must not be interpolated at YAML parse time** to prevent secret exposure.

## 12. Step Config and Sharing Pipelines Across Repositories

### 12.1. `definitions.step-config` Is a Different Mechanism

Besides `definitions.steps` and YAML anchors, Bitbucket Cloud offers **Step config** to define reusable step-environment options—such as `image` and `size`—and apply them via `config`:

```yaml
definitions:
  step-config:
    java:
      image: maven:3.9-eclipse-temurin-21
      size: 2x

pipelines:
  default:
    - step:
        config: java
        name: Build
        script:
          - mvn -B -ntp clean verify
    - step:
        config: java
        name: Print Java version
        script:
          - java -version
```

This reuses **step environment options**, unlike anchors which copy an entire step mapping. Per `Step options` documentation, Step config merges at the **top level**; overridden lists/blocks **replace** rather than append. Verify workspace availability and current schema before mixing with legacy YAML patterns.

### 12.2. Anchors Do Not Share Across Repositories

`&verify` works only within **the same YAML document**. If a workspace has 30 repositories, copying an anchor into each repo still leaves 30 configurations to maintain.

Atlassian offers **Share Pipelines Configurations** via export/import across repositories in a workspace, subject to plan eligibility (docs state **Bitbucket Premium** is required to export). When using it:

- Identify the governed source repository exporting the pipeline definitions.
- Check read/access permissions and plan requirements before importing.
- Note that `definitions.caches`/`services`, `image`, and global settings may be drawn from the **exporting repository** per official precedence rules rather than auto-merging with the importer.
- Version shared pipelines and assess downstream impact before updating.
- Never treat export/import as a way to bypass reviews, branch restrictions, or secret management.

This lesson focuses on reuse **within a single `bitbucket-pipelines.yml`**. Cross-repository sharing is a broader CI governance topic covered in its own documentation.

## 13. Common Errors and Fixes

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| YAML reports unknown alias | `*verify` used before `&verify` is defined, or typo | Verify declaration order and exact anchor name. |
| YAML fails to parse at `<<:` | Wrong indentation or anchor does not point to a mapping | Fix `- step:` / `<<: *...` alignment and target type. |
| Pipeline skips tests on `main` | Overriding `script` replaced the entire base step list | Inspect resolved script; add a new step instead of partial overrides. |
| One branch uses an older JDK | Copy-pasted step drifted instead of sharing an anchor | Consolidate into one anchor and inspect all branch selectors. |
| Step declared yet never runs | Defined in `definitions.steps` but never referenced in `pipelines` | Add `- step: *anchor` under the appropriate trigger. |
| Cache defined but unused | Missing `caches: - name` on the step | Enable the cache on the step that needs it. |
| Cache does not speed up builds | Cold first run, wrong path/key, or expired cache | Inspect cache logs and file-based keys; don't mistake stale output for tests. |
| Test database fails to start | Defined in `definitions.services` without `services` on the step | Attach service to the step and check env vars/readiness. |
| JAR artifact disappears in next step | Step containers are isolated and `artifacts` was omitted | Declare artifact globs on the producing step. |
| Pipe reports missing variable | Typo, missing secured variable, or out-of-scope value | Check the pipe README for that version and verify variable scope/permissions. |
| Pipe sends notifications to the wrong place | Colliding workspace/repo/deployment variable | Inspect precedence and validate destination in a test channel. |
| Pipe version not found | Non-existent tag/version or unreachable image registry | Check the official pipe repository and pin a valid tag. |
| Pipe fails with permission error | Token lacks required scope or target service access | Grant least-privilege scope without needlessly granting workspace Admin. |
| PR triggers two similar builds | `branches`/`default` and `pull-requests` both match | Review trigger rules and align with CI policy. |
| Builds pass yet PR cannot merge | Missing approvals, unresolved tasks, or other merge checks | Inspect PR merge checklist and branch restrictions. |
| Local linter disagrees with Bitbucket | Local YAML linter differs from Pipelines schema | Use Bitbucket's validator and test on a feature branch. |
| CI leaks secrets in logs | Debug flags, pipe inputs/logs, or artifacts capture credentials | Disable sensitive logging, rotate credentials, audit permissions and history. |
| Shared config change breaks many branches | Edited a widely used anchor without enough testing | Review blast radius, test via PRs, and validate `develop`/`main`. |

## 14. Guided Practice Lab

### 14.1. Scenario

The team manages Maven repository `nhom-san-pham/api-service-lab` with branches `develop`, `main`, and PRs. Goals:

1. Reuse a single **step** running `mvn clean verify`.
2. Use a shared **custom Maven cache**.
3. Customize the **display name** for the step on `main` without dropping tests.
4. Add a second step on `main` that only prints a log message; **send no external data**.
5. Understand how to swap the log step for a pipe later **if** the organization approves the integration.

### 14.2. Part A — Baseline Configuration

In an **authorized test repository**, create a feature branch and place the YAML from **section 8** into `bitbucket-pipelines.yml`. Verify:

- `&verify-java` is declared only once.
- `*verify-java` is reused on PR and `develop`.
- `<<: *verify-java` on `main` overrides only `name`.
- `maven-deps` defines path and key and is referenced from the step.
- `&summarize` runs **after** verification on `main` passes.

Run the Bitbucket YAML validator and open a PR for peer review.

### 14.3. Part B — Observing Override Behavior

On a **separate test branch**, temporarily modify the `main` step as follows:

```yaml
- step:
    <<: *verify-java
    name: Demo wrong script override
    script:
      - echo "Only echo, tests were replaced"
```

**Question:** Does Maven `clean verify` still execute? **Answer: No.** Because `script` replaces the entire list. Never merge this broken version to `main`; revert it immediately after observing and verifying via code review and the YAML validator.

### 14.4. Part C — Evaluating a Pipe

If your organization permits testing a Slack integration:

1. Ask an authorized admin to create a Slack Incoming Webhook in a test workspace/channel.
2. Store the URL in `SLACK_WEBHOOK_URL` as a secured variable, never as a literal in YAML.
3. Choose a **specific pipe version** from its official README.
4. Add `&notify-success` from section 10 to a **`custom` pipeline** or appropriate lab branch.
5. Run a test; confirm notifications fire **only after the step succeeds** and contain no sensitive data.
6. Remove the test config and revoke/rotate the webhook URL once done.

If external integrations are not allowed, analyze **the YAML structure, permissions, and required variables** on paper; the lab is still complete without sending live notifications.

### 14.5. Operational and Permission Practice Questions

| Scenario | Question to answer |
| --- | --- |
| `mvn verify` changed to `mvn package` in the anchor | Which branches are affected? Are all required tests still running? |
| A developer overrides `script` on `main` | How do you catch that a security scan step was dropped? |
| Cache `maven-deps` misses after editing `pom.xml` | What should you verify before manually clearing caches? |
| Notification pipe needs `SLACK_WEBHOOK_URL` | At which scope should it live to avoid over-privileging? |
| Pipe uses `:latest` and breaks the next day | How do you pin versions deterministically and inspect changes? |
| Pipe step fails even though build passed | How should dashboards/PRs distinguish notification failure from test failure? |
| One PR push triggers two pipelines | Which triggers overlap, and which job do merge checks require? |

### 14.6. Lab Result Log Template

```text
Workspace / repository: [test repo]
Branch / PR: [branch, PR ID]
Image / JDK: [tag or digest, java -version]
Definitions:
  - steps: [anchor names]
  - caches: [cache name, key.files, path]
  - services: [service name or none]
Aliases / overrides: [triggers used, overridden fields]
Build result: [step status, URL, commit hash]
Tests: [test count, XML report]
Artifacts: [path, present/absent]
Pipe: [unused / approved pipe name and version]
Secrets: [variable names only, never values]
Conclusion: [reused properly / issues and risks to fix]
```

## 15. Self-Check Questions

1. What is the difference between a YAML anchor, `definitions`, and a pipe?
2. What do `&build-test` and `*build-test` do? Can an alias be used before its anchor is declared?
3. Why does `- step: <<: *build-test` allow overriding the step name?
4. Does overriding `script` append commands or replace the whole list?
5. If you declare a step under `definitions.steps` without referencing it in `pipelines`, does it run?
6. How does `definitions.caches` differ from `artifacts`?
7. Why does `definitions.services` not automatically start a database in every step?
8. Where do pipes belong in YAML, and where should you verify their input variables?
9. Why should you pin a specific pipe version instead of using `:latest` in critical CI?
10. If you want a notification **after verification succeeds**, in what order should the pipe step be placed?
11. If you need a notification when verification **fails**, why is a subsequent step insufficient?
12. How do secured repository variables differ in scope from deployment variables?
13. How does `definitions.step-config` differ from reusing an entire step with a YAML anchor?
14. Do YAML anchors automatically share across repositories? When should you look at shared Pipelines configs?
15. What checks ensure an anchor edit does not silently skip mandatory builds or scans?

## 16. Completion Checklist

- [ ] I can explain the reuse scopes of YAML anchors, `definitions`, and pipes.
- [ ] I can write valid `&anchor`, `*alias`, and `<<: *anchor` syntax.
- [ ] I know overriding `script` replaces the command list rather than appending to it.
- [ ] I can declare `definitions.steps` and reuse them across branches and PRs.
- [ ] I can declare `definitions.caches` and reference them inside steps.
- [ ] I understand services must be defined and explicitly enabled per step.
- [ ] I know the Pipelines YAML lives at the repository root and requires code review.
- [ ] I know pipes are invoked inside `script` with input `variables`.
- [ ] I know how to inspect a pipe's README, version, and permission footprint before using it.
- [ ] I never place tokens, webhook secrets, or credentials into YAML, logs, or artifacts.
- [ ] I can distinguish a subsequent step from `after-script` for failure handling.
- [ ] I tested a reusable Maven pipeline across multiple triggers in a lab repository.
- [ ] I can inspect caches, artifacts, build logs, and PR merge checklists.
- [ ] I understand Step config and shared configurations as conditional scaling options.
- [ ] I can explain why editing one anchor can impact multiple branches simultaneously.

**Conclusion:** Advanced Pipelines configurations should be reused with discipline: **YAML anchors** eliminate mapping duplication, **`definitions`** centralize step/cache/service libraries, and **pipes** package vetted integrations. The real payoff is ensuring **all branches enforce consistent build/test standards**, while overrides, secret management, and releases remain subject to review, verification, and least-privilege controls just like application code.

## Official References

- [YAML anchors — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/yaml-anchors/)
- [Cache, service container, step config, and export pipelines definitions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-and-service-container-definitions/)
- [Bitbucket Pipelines configuration reference — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/)
- [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Caches — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Databases and service containers — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/databases-and-service-containers/)
- [Use pipes in Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-pipes-in-bitbucket-pipelines/)
- [What are pipes? — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/what-are-pipes/)
- [Advanced techniques for writing pipes — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/advanced-techniques-for-writing-pipes/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Share Pipelines Configurations — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/share-pipelines-configurations/)
- [YAML templating — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/yaml-templating/)
- [Slack notification example via Pipes — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-send-custom-data-generated-from-bitbucket-pipelines-to-slack/)
