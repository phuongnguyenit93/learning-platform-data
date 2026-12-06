# Using include:rules for Conditional Configuration Loading

A GitLab CI/CD pipeline can be split into multiple configuration files to make it easier for teams to maintain and reuse. However, not every pipeline needs to load every configuration. A project with frontend and backend may only need frontend jobs when frontend files change; deployment configuration is only needed on the default branch; Docker configuration only makes sense when the repository has a Dockerfile. `include:rules` allows GitLab to decide whether to include each configuration file into the pipeline right when parsing the configuration.

This lesson belongs to the **Reusable Configurations** chapter of the **Hands-On GitLab CI/CD Pipeline Design with .gitlab-ci.yml** module. Learners will use `include:rules:if`, `include:rules:exists`, and `include:rules:changes` to load configuration files based on pipeline source, CI/CD variables, file existence, and scope of changes, while understanding how GitLab merges included files, variable limitations, and how to test conditional configurations.

## 1. What problem does include:rules solve?

The `include` keyword allows splitting pipeline configuration into small YAML files. The root `.gitlab-ci.yml` file can load configurations from the same repository, another project, an external URL, a GitLab template, or a CI/CD component. With `include:local`, the file must reside in the same repository and on the same branch/ref as the configuration file containing the include statement; paths are relative to the repository root directory.

If every file were always loaded, pipelines could contain many jobs unrelated to the current change. `include:rules` helps load files only when appropriate conditions apply:

- Load merge request test configuration only when the pipeline source is `merge_request_event`.
- Load frontend configuration only when files in `frontend/` or a shared UI library change.
- Load Docker configuration only when the repository contains a `Dockerfile`.
- Load release configuration only when the pipeline runs on the default branch.
- Load security templates from a shared project only when the project requires policy-based scanning.

Conditions are evaluated when GitLab creates the pipeline and parses the configuration. Selected files are merged into the overall configuration before jobs are scheduled. Thus, `include:rules` decides **which configuration files are loaded**, not whether a command runs while a job is executing.

## 2. Distinguishing workflow:rules, include:rules, and job rules

These three layers of conditions play different roles:

| Configuration | Question answered | Scope of impact |
|---|---|---|
| `workflow: rules` | Should the pipeline be created? | Entire pipeline |
| `include:rules` | Should this configuration file be loaded into the pipeline? | A single include entry |
| `rules` in a job | Should this job be added to the created pipeline? | A single job |

For example, a pipeline may only be created for branches and merge requests. Once the pipeline is created, GitLab can load the frontend configuration file if frontend files changed. Inside that file, test jobs can still have their own `rules` to select the right pipeline sources.

If a file is not loaded, the jobs and settings defined in that file do not exist in the pipeline. If the file is loaded, individual jobs inside it can still be excluded by job-level `rules`.

```mermaid
flowchart TD
    A[GitLab receives pipeline creation event] --> B{workflow:rules allows?}
    B -- No --> C[Do not create pipeline]
    B -- Yes --> D[Evaluate each include]
    D --> E{include:rules matches?}
    E -- Yes --> F[Load and merge configuration file]
    E -- No --> G[Skip included file]
    F --> H[Evaluate rules for each job]
    G --> H
    H --> I[Add matching jobs to pipeline]
```

Choose the right condition level. If the goal is to skip a group of jobs when there are no frontend changes, you can use job-level `rules:changes` in the frontend file. If the goal is not to load the frontend configuration at all, use `include:rules:changes`.

## 3. Basic syntax of include:rules

`include:rules` is placed inside each entry of the `include` list. The main supported condition types are:

- `if`: evaluates a CI/CD variable expression.
- `exists`: checks whether a file or path exists in the repository.
- `changes`: checks whether files changed relative to a comparison baseline.

Simple example:

```yaml
include:
  - local: '/ci/deploy.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME == "main"'
```

In this example, GitLab only loads `/ci/deploy.yml` when the ref is `main`; replace `main` with your project's default branch name. Jobs in the loaded file join the overall configuration and remain subject to job-level `rules` if present.

Multiple rules can be declared:

```yaml
include:
  - local: '/ci/release.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
      - if: '$CI_COMMIT_REF_NAME == "main"'
```

Rules in the list are evaluated in order. When a rule matches, the include is processed according to that rule and GitLab stops evaluating subsequent rules. Separate rules can be understood as alternative cases: either a tag or the default branch can cause the file to be loaded.

Within a single rule, if multiple conditions such as `if`, `exists`, and `changes` are combined, all conditions in that rule must match together. Example:

```yaml
include:
  - local: '/ci/frontend.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          - 'frontend/**/*'
          - 'packages/ui/**/*'
```

Here, the pipeline must be a merge request pipeline **and** must have changes in at least one of the listed paths. Multiple paths in a `changes` list are evaluated with OR logic.

### when in include:rules

Starting with GitLab 16.2, `include:rules` supports `when: never` and `when: always`. They allow expressing exclusions or forced loading when a rule is evaluated:

```yaml
include:
  - local: '/ci/experimental.yml'
    rules:
      - if: '$DISABLE_EXPERIMENTAL == "true"'
        when: never
      - if: '$CI_COMMIT_REF_NAME == "main"'
        when: always
```

The first rule excludes the include when `DISABLE_EXPERIMENTAL` equals `true`. If the first rule does not match, the next rule can load the file on the default branch. Because the first-match rule stops at the first matching rule, place exclusion conditions before broader allowance conditions.

Do not use all job-level `rules` keywords in includes. `include:rules` only supports the subset published by GitLab; job-specific attributes such as `allow_failure`, `start_in`, or `needs` are not conditions for an include entry.

## 4. Using include:rules:if with CI/CD variables

`include:rules:if` is appropriate when configuration depends on pipeline source, branch, tag, or project-managed variables.

Example loading merge request test configuration and release configuration:

```yaml
include:
  - local: '/ci/merge-request.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

  - local: '/ci/release.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME == "main"'

  - local: '/ci/tag-release.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
```

Result:

- Merge request pipelines load `merge-request.yml`.
- Pipelines on the default branch load `release.yml`.
- Pipelines created from tags load `tag-release.yml`.

In the example, `main` is an illustrative default branch name; replace it with your project's branch name. The tag condition uses `CI_COMMIT_REF_NAME` and a `vMAJOR.MINOR.PATCH` tag convention, as this is a ref variable supported in include context.

Certain variables can be used in `include`, including project/group/instance variables, certain predefined variables such as `CI_PROJECT_*`, `CI_PIPELINE_SOURCE`, `CI_PIPELINE_TRIGGERED`, `CI_COMMIT_REF_NAME`, along with trigger variables, scheduled pipeline variables, and manual pipeline run variables.

Not all variables are available at this stage. Because GitLab processes includes before creating jobs:

- Do not use variables declared inside a job.
- Do not use variables created inside `script`.
- Do not use variables from a previous job's dotenv report.
- Do not use variables declared in the global `variables` of the same YAML file as inputs for includes.

The following example does not work as expected:

```yaml
variables:
  INCLUDE_BACKEND: "true"

include:
  - local: '/ci/backend.yml'
    rules:
      - if: '$INCLUDE_BACKEND == "true"'
```

Global YAML variables do not yet exist in the include-processing environment. Use project/group/instance CI/CD variables managed in the GitLab UI, trigger variables, supported predefined variables, or a condition evaluable directly from the repository.

## 5. Using include:rules:exists based on repository structure

`include:rules:exists` loads configuration when the repository contains a specific file or directory. This is useful for monorepos or projects with multiple application types.

For example, only load Docker configuration when the repository has a Dockerfile:

```yaml
include:
  - local: '/ci/docker-build.yml'
    rules:
      - exists:
          - 'Dockerfile'
          - 'docker/Dockerfile'
```

If at least one path exists, the rule matches and `/ci/docker-build.yml` is loaded. Paths are evaluated relative to the repository in the include context.

A monorepo example:

```yaml
include:
  - local: '/ci/frontend.yml'
    rules:
      - exists:
          - 'apps/web/package.json'

  - local: '/ci/backend.yml'
    rules:
      - exists:
          - 'services/api/go.mod'

  - local: '/ci/mobile.yml'
    rules:
      - exists:
          - 'apps/mobile/pubspec.yaml'
```

Each configuration is loaded only when the marker of the corresponding application is present in the repository. This works well when component directories have relatively independent lifecycles.

### Notes on the exists check context

With `include:rules:exists`, GitLab checks files in the project and ref containing the `include` statement. With nested includes or included files from another project, the project/ref checked may be that of the configuration file containing the include, not necessarily the project running the pipeline.

This easily causes confusion. For instance, an application project's `.gitlab-ci.yml` includes a file from a template project. If that template file has its own include with `rules:exists`, GitLab may search for files in the template repository. To check another repository, in versions supporting `rules:exists:paths` and `rules:exists:project`, you can specify the project and ref explicitly:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: 'v2.4.0'
    file: '/templates/optional-backend.yml'
    rules:
      - exists:
          paths:
            - 'services/api/go.mod'
          project: 'platform/application'
          ref: 'main'
```

The pattern above illustrates specifying where GitLab looks for files. `rules:exists:paths` and `rules:exists:project` were introduced in GitLab 16.11 and became generally available in 17.0; verify your GitLab version supports the `paths`, `project`, and `ref` attributes in `rules:exists` before adopting them. `exists` cannot be used to check artifacts generated by jobs, because includes are evaluated before jobs run and artifacts are uploaded.

## 6. Using include:rules:changes based on modified files

`include:rules:changes` loads a configuration file when relevant paths change. This is a common way to reduce unnecessary jobs in a monorepo.

Example loading frontend configuration only when changes occur in frontend or shared UI:

```yaml
include:
  - local: '/ci/frontend.yml'
    rules:
      - changes:
          - 'frontend/**/*'
          - 'packages/ui/**/*'
          - 'package-lock.json'
```

If `frontend.yml` contains only frontend jobs, backend changes will not cause this file to be loaded. If the shared library changes and could affect the frontend, the `packages/ui/**/*` path ensures frontend configuration is still loaded for testing.

`if` and `changes` can be combined:

```yaml
include:
  - local: '/ci/backend.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          - 'backend/**/*'
          - 'shared/database/**/*'
```

Both conditions must match: the pipeline is a merge request pipeline and the changes touch the backend or shared database library.

### Comparison baseline for changes

How GitLab determines changes depends on the pipeline type:

- For merge request pipelines, GitLab compares changes against the merge request's target branch.
- For branch pipelines created by a push, GitLab compares against the previous commit on the branch.
- For tag pipelines, schedules, or pipelines without a corresponding Git push event, `changes` may always match if no comparison baseline is specified.
- When creating a new branch, `changes` may also match because there is no previous commit to compare against.

If you want to use `changes` for scheduled pipelines or pipelines without push events, specify `compare_to` inside the `changes:paths` structure:

```yaml
include:
  - local: '/ci/nightly-backend.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "schedule"'
        changes:
          paths:
            - 'backend/**/*'
          compare_to: 'refs/heads/main'
```

In the example, GitLab compares the backend paths of the pipeline's ref against `refs/heads/main`. Choose a baseline fitting your workflow. If the scheduled pipeline runs on `main` itself, comparing against `main` may detect no changes; choose a meaningful baseline.

`include:rules:changes` has been supported since GitLab 16.4. `compare_to` helps control the baseline, but consider merged results pipelines and forks carefully, as the compared ref can yield unexpected results.

## 7. Merging multiple configuration files after include

When an include is selected, GitLab reads the file and merges its content into the overall configuration. Included files are processed first, and then configuration in the root `.gitlab-ci.yml` is merged last, regardless of where the `include` keyword appears in the file.

Example:

```yaml
# .gitlab-ci.yml
include:
  - local: '/ci/common.yml'
  - local: '/ci/backend.yml'

stages:
  - verify
  - test

backend_tests:
  variables:
    TEST_MODE: "strict"
```

Suppose `/ci/backend.yml` also defines the `backend_tests` job. GitLab merges both definitions according to configuration merge rules. The definition in the root file can add to or override corresponding keys in the included configuration.

Key points to remember:

- Includes are merged in order of declaration; a later included file can override overlapping settings from an earlier included file.
- The root `.gitlab-ci.yml` configuration is merged after included files and takes final precedence on duplicate keys.
- Mappings can be deep-merged according to the configuration structure.
- Do not assume lists such as `script`, `rules`, and `stages` are appended; array values can be replaced by a later definition.
- Duplicate job names can be an intentional way to customize a template, but can also cause unintended overrides.

Therefore, when multiple files define the same job, inspect the merged configuration produced by GitLab rather than reading a single file in isolation. Use CI Lint or Pipeline Editor to inspect the merged result and catch errors.

## 8. Complete example: monorepo loading configuration by component

Suppose a repository has the following structure:

```text
.
├── .gitlab-ci.yml
├── ci/
│   ├── common.yml
│   ├── frontend.yml
│   ├── backend.yml
│   ├── docker.yml
│   └── release.yml
├── frontend/
├── backend/
├── shared/
└── Dockerfile
```

The root `.gitlab-ci.yml` can load configurations as follows:

```yaml
include:
  # Shared jobs in all allowed pipelines.
  - local: '/ci/common.yml'

  # Load frontend only when frontend or shared UI changes.
  - local: '/ci/frontend.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          - 'frontend/**/*'
          - 'shared/ui/**/*'

  # Load backend only when the repository contains backend source code.
  - local: '/ci/backend.yml'
    rules:
      - exists:
          - 'backend/go.mod'

  # Load container build jobs only if a Dockerfile exists.
  - local: '/ci/docker.yml'
    rules:
      - exists:
          - 'Dockerfile'

  # Load release workflow only on the default branch.
  - local: '/ci/release.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME == "main"'

stages:
  - verify
  - test
  - package
  - deploy
```

In this configuration, `common.yml` is always loaded. The remaining files depend on the type of change, repository structure, or running branch.

Example `ci/frontend.yml`:

```yaml
frontend_lint:
  stage: verify
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm run lint

frontend_tests:
  stage: test
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm test
```

Example `ci/backend.yml`:

```yaml
backend_tests:
  stage: test
  image: golang:1.24-alpine
  script:
    - cd backend
    - go test ./...
```

These examples only illustrate structure. Real repositories need accurate include files and commands tailored to the application. If an include is not loaded, jobs in that file do not appear; if an include is loaded but a job has its own non-matching rules, that job can still be excluded.

## 9. Combining include:rules with shared configuration in another project

Many teams store CI/CD templates in a dedicated project for reuse across applications. `include:project` loads files from that project:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: 'v3.2.1'
    file: '/security/dependency-scan.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME == "main"'
```

GitLab loads the security template only on the default branch. `project` identifies the project containing the file; `ref` identifies the branch, tag, or commit; `file` identifies the file path inside the template project.

Prefer pinning templates to a protected tag or commit SHA rather than pointing to a mutable branch. If a template on a branch changes, the exact same application pipeline config could receive different contents on the next run. Version pinning ensures configuration changes are reviewable and reproducible.

With `include:remote`, files are fetched from an external URL. Only use trusted sources. Starting with GitLab 17.9, `include:integrity` allows declaring a Base64 SHA-256 digest so GitLab verifies remote file contents before processing. If downloaded contents do not match the checksum, the pipeline fails.

## 10. Common errors and troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| Job does not appear | Include was not loaded because rules did not match | Check `CI_PIPELINE_SOURCE`, condition variables, and paths |
| Include always loads despite no file changes | Pipeline lacks a push event so `changes` always matches | Add `if` to restrict pipeline source or use `compare_to` |
| Exists-based include does not work | File is in a different project/ref than the context GitLab checks | Check the project/ref containing the include statement and use exists paths/project/ref if needed |
| Variable in `include:rules:if` is empty | Used a job/global YAML variable unavailable at include time | Use supported predefined or project/group/instance variables |
| Pipeline reports included file not found | Wrong path, wrong ref, or file not yet committed | Verify local path, project, ref, and filename |
| Job is overridden | Multiple files define the same job name or global keyword | Inspect merged configuration and include order |
| Pipeline reports stage does not exist | Loaded file declares a job using a stage missing from final config | Declare the required stage in the root config or included file |
| Template changes alter previous pipeline behavior | Include points to a branch or mutable ref | Pin the template with a protected tag or commit SHA |

When debugging, check in this order:

1. Whether the pipeline is allowed by `workflow:rules`.
2. The actual values of variables used in includes.
3. Which `if`, `exists`, or `changes` rule matched.
4. Whether the file exists at the declared project/ref and path.
5. Whether the loaded file defines valid jobs/stages.
6. Whether job-level `rules` excluded the job after including.

Do not print secrets or all environment variables to logs solely for diagnosis. You may print non-sensitive variables such as `CI_PIPELINE_SOURCE`, `CI_COMMIT_REF_NAME`, and `CI_PROJECT_PATH`.

## 11. Hands-on exercise: conditional configuration loading

Perform these steps in a test project or dedicated branch. Create small configuration files to observe include behavior.

**Step 1 — Create a shared configuration file.**

Create `ci/common.yml` with a simple check job and include it without rules. Confirm the job appears in the pipeline.

**Step 2 — Test including by pipeline source.**

Create `ci/merge-request.yml` with a merge request check job. Use `include:rules:if` to load the file only when `CI_PIPELINE_SOURCE` equals `merge_request_event`. Compare branch pipelines and merge request pipelines.

**Step 3 — Test including by file existence.**

Create `ci/docker.yml` and declare an include with `exists: Dockerfile`. Run a pipeline when the repository has a Dockerfile, then rename the file in a test branch and observe which configurations load.

**Step 4 — Test including by changes.**

Create `ci/frontend.yml`. Declare `changes` for `frontend/**/*` and `shared/ui/**/*`. Create a merge request with frontend changes, then test a change touching only the backend.

**Step 5 — Combine if and changes.**

Add the condition `CI_PIPELINE_SOURCE == "merge_request_event"` into the same rule with `changes`. Confirm both pipeline source and changed path conditions must match.

**Step 6 — Test pipelines without push events.**

Run a scheduled or manual pipeline that uses `changes`. Observe that the changes condition may always match without a baseline. Try `compare_to` with an appropriate ref for comparison.

**Step 7 — Inspect the merged configuration.**

Use CI Lint or Pipeline Editor to inspect the combined configuration. Check stages, duplicate job names, variables, and rules after files are loaded.

Upon completion, learners should be able to explain:

1. How `include:rules` differs from job-level `rules` in scope of impact.
2. Which scenarios fit `if`, `exists`, and `changes`.
3. Why variables created inside jobs cannot be used to decide includes.
4. Why `changes` can always match in scheduled or tag pipelines.
5. Which project/ref GitLab checks for `exists` during nested includes.
6. How configuration in the root `.gitlab-ci.yml` affects keys shared with included files.
7. Why pinning refs is recommended when loading templates from a shared project.

## 12. Design principles

Organize configuration files along meaningful project boundaries: application components, pipeline types, or environments. Use `include:rules:if` for source and variable conditions, `include:rules:exists` for repository structure, and `include:rules:changes` for file modifications.

Keep the root file readable and avoid duplicated logic. Place required stages in the overall configuration; use job-level rules for fine-grained per-job control. Verify `changes` baselines, `exists` project/ref context, and which variables are available at include time. For external templates, pin versions and review changes before applying them.

## 13. Conclusion

`include:rules` helps GitLab load configurations conditionally during pipeline creation. The three main conditions are `if` on CI/CD variables, `exists` on repository files, and `changes` on modified paths. Multiple conditions can be combined within one rule to require all of them to match.

Clearly distinguish `workflow:rules`, `include:rules`, and job-level `rules`; each layer resolves a different decision. When loading files from multiple projects or pipeline sources, verify variable limitations, the project/ref used for file lookups, `changes` comparison baselines, and configuration merge rules. This organization keeps pipelines concise, reusable, and carrying only the jobs truly needed.

## References

- [GitLab Docs: Use CI/CD configuration from other files](https://docs.gitlab.com/ci/yaml/includes/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/)
