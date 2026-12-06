# Reducing Unrelated Jobs with Path-Based Change Rules

In a repository containing multiple applications or components, not every change needs to run the entire pipeline. A change confined to `frontend/` usually does not require rebuilding a Java service in `backend/`; conversely, editing a shared library can affect multiple components at once. GitLab CI/CD lets you use `rules:changes` to create jobs only when relevant paths change.

Filtering jobs by path reduces wait times, runner load, and pipeline costs. To avoid missing tests, teams must clearly map relationships between directories, shared dependencies, and corresponding jobs, while understanding which baseline GitLab compares changes against in each pipeline type.

## 1. What is `rules:changes` used for?

`rules:changes` inspects the list of changed files in a pipeline's diff. If one or more patterns match, the rule evaluates to true and the job can be added to the pipeline.

Simple example:

```yaml
frontend_tests:
  stage: test
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm test
  rules:
    - changes:
        - frontend/**
        - package.json
        - package-lock.json
```

The `frontend_tests` job is selected only when one of the listed paths changes. Patterns in the same list have an OR relationship: if any single pattern matches, the `changes` condition is satisfied.

`rules` are evaluated by GitLab when creating the pipeline, before a Runner executes the job. Therefore, `rules:changes` determines whether a job appears in the pipeline; it does not inspect files during script execution and does not automatically restrict which files a job can read.

## 2. What baseline does GitLab compare changes against?

The outcome of `rules:changes` depends on the pipeline source. The same configuration can produce different results across merge requests, branch pushes, tags, or schedules.

| Pipeline type | How GitLab determines changes by default | Notes |
|---|---|---|
| Merge request pipeline | Compares source branch changes against the merge request's target branch. | Suitable for running only jobs relevant to the MR diff. |
| Pipeline from branch push | Compares against the previous commit on the branch. | Jobs react to changes in the current push. |
| First push of a new branch | `rules:changes` may evaluate to true for all paths. | There is no prior commit on the branch to serve as a baseline. |
| Tag pipeline | No branch-style push diff; `changes` may always be true. | Combine with `if` on pipeline source or use `compare_to`. |
| Schedule, web/manual, API, or non-push pipelines | No push event to compare; `changes` may always be true. | If you do not want jobs to run, restrict using `if: $CI_PIPELINE_SOURCE`. |

This is a common reason why jobs intended to run only when files change still appear in scheduled or tag pipelines. When using `rules:changes`, combine it with `if` to constrain the exact pipeline types.

## 3. Combining `if` and `changes` in the same rule

Conditions within a single `rules` entry must all evaluate to true. For example, a job that runs only in merge request pipelines and only when frontend files change:

```yaml
frontend_tests:
  stage: test
  script:
    - cd frontend
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - frontend/**
          - package.json
          - package-lock.json
    - when: never
```

In the first rule, both `if` and `changes` must be satisfied. If the pipeline is not an MR or no path matches, the first rule does not match; the final `when: never` rule prevents the job from being added.

Entries in a `rules` list are evaluated in order. GitLab stops at the first matching rule and applies its attributes. Therefore, placing a broad rule like `- when: always` at the top can prevent subsequent `changes` rules from ever being evaluated.

## 4. Using `paths` to list files and directories

You can write a list directly under `changes` or use the mapping form with `paths`:

```yaml
rules:
  - changes:
      paths:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
```

Patterns are evaluated relative to the repository root. Common patterns:

| Pattern | Intended meaning |
|---|---|
| `frontend/**` | Files and directories inside `frontend/`. |
| `frontend/**/*` | Files at all levels inside `frontend/`. |
| `frontend/*.json` | JSON files directly under `frontend/`. |
| `**/*.gradle` | Files ending in `.gradle` across multiple levels of the repository. |
| `pom.xml` | The `pom.xml` file at the repository root. |
| `services/api/**` | All contents of the API service. |

Use clear, consistent, and easily reviewable patterns. Do not assume `frontend/` or `frontend/*` covers all subdirectory levels; when all levels are needed, use an appropriate recursive pattern such as `frontend/**/*`.

Patterns in `changes` are processed by GitLab according to the platform's glob rules. Avoid using absolute runner machine paths, `./` prefixes, or paths outside the repository. If a root configuration file affects every component, list that file in all relevant job groups or create a shared configuration check job.

## 5. `compare_to` for new branches and stable baselines

On the first push to a new branch, GitLab may treat all paths as changed by default because there is no prior commit on the branch. `rules:changes:compare_to` lets you specify a ref as the comparison baseline.

Example comparing a feature branch against the default branch `main`:

```yaml
frontend_tests:
  stage: test
  script:
    - cd frontend
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - frontend/**
          - shared/ui/**
          - package.json
          - package-lock.json
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - frontend/**
          - shared/ui/**
          - package.json
          - package-lock.json
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      changes:
        paths:
          - frontend/**
          - shared/ui/**
          - package.json
          - package-lock.json
    - when: never
```

In the example, `main` is the repository's default branch. Replace it with the actual ref if the project uses another name. MR pipelines compare against the target branch per the MR context; pushes to feature branches compare against `main`; pushes to `main` itself use the default comparison against the previous commit to avoid comparing the branch to itself.

GitLab supports variables in `compare_to` in newer versions (from GitLab 17.2). If your instance supports it, you can use `refs/heads/$CI_DEFAULT_BRANCH` to avoid hardcoding `main`. On older versions, use an appropriate static ref or upgrade GitLab before adopting variable syntax.

`compare_to` only changes the comparison baseline of `changes`; it does not automatically create MR pipelines, nor does it replace restricting pipeline sources with `if`.

## 6. Designing path rules for monorepos

In a monorepo, each component typically has a primary set of paths and some shared dependencies. Example:

```text
repository/
├── .gitlab-ci.yml
├── frontend/
│   ├── src/
│   └── package.json
├── backend/
│   ├── src/
│   └── pom.xml
├── shared/
│   ├── ui/
│   └── server/
├── infra/
└── scripts/
```

You can build a path-to-job matrix:

| Changed path | Jobs to run |
|---|---|
| `frontend/**`, `shared/ui/**` | Frontend lint, test, and build. |
| `backend/**`, `shared/server/**` | Backend compile, test, and package. |
| `infra/**` | Infrastructure configuration checks and related policies. |
| `.gitlab-ci.yml`, `ci/**` | Pipeline configuration checks or shared verification jobs. |
| `scripts/**` | Test/lint for scripts and components depending on those scripts. |
| Root lockfiles or build configs | Components using those dependencies or build configurations. |

Do not look solely at the directory containing the modified file. For example, `shared/ui/**` can affect the frontend; a root `pom.xml` can affect every Maven module. Include shared dependencies in the rules of all affected jobs so tests are not missed.

### Independent frontend and backend job example

```yaml
stages:
  - lint
  - test
  - build

frontend_lint:
  stage: lint
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm run lint
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - when: never

frontend_tests:
  stage: test
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - when: never

backend_tests:
  stage: test
  image: maven:3.9.9-eclipse-temurin-21
  script:
    - cd backend
    - mvn -B -ntp test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - backend/**
        - shared/server/**
        - pom.xml
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        - backend/**
        - shared/server/**
        - pom.xml
    - when: never

frontend_build:
  stage: build
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm run build
  artifacts:
    paths:
      - frontend/dist/
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - when: never
```

This is a skeleton example. In a real project, adjust working directories, lockfiles, toolchains, and scripts to match the repository layout. If `package.json`/`package-lock.json` live inside `frontend/`, use `frontend/package.json` and `frontend/package-lock.json` instead of root paths like the abbreviated example.

The example above uses default comparisons for branch pushes. Because the first push of a new branch can cause `changes` to match all paths, if you want to avoid running all jobs on the first push, apply `compare_to` as shown in the previous section for feature branches.

## 7. Handling shared files and root configurations

Filtering jobs too tightly can leave broadly impactful changes without enough testing. List shared dependencies and include them in rules.

Example:

| File or directory | Affected components |
|---|---|
| `shared/contracts/**` | Frontend, backend, and contract tests. |
| `shared/ui/**` | Frontend and visual/component tests. |
| `shared/server/**` | Backend and integration tests. |
| `gradle/**`, `gradlew`, `settings.gradle*` | Related Gradle modules. |
| `pom.xml`, `.mvn/**`, `mvnw` | Related Maven modules. |
| `Dockerfile`, `.dockerignore` | Image build jobs for services using that Dockerfile. |
| `.gitlab-ci.yml`, `ci/**` | Pipeline configuration check jobs or jobs affected by CI templates/scripts. |

For root config files impacting every component, include them in every relevant path list or run a common check job. If using shared pipeline configs via `include`, changes in a template project do not necessarily appear as changed paths in consumer repositories; a separate template versioning and upgrade workflow is required.

## 8. Avoiding `needs` errors when an upstream job is skipped

When filtering jobs with `rules:changes`, a job may be omitted from the pipeline. If another job declares a required `needs` dependency on a skipped job, GitLab may fail pipeline creation because the dependency does not exist.

Example of an aggregation job that must run even when the frontend build is not created:

```yaml
package_release:
  stage: build
  needs:
    - job: frontend_build
      optional: true
  script:
    - ./ci/package-release.sh
```

`needs:optional: true` allows the pipeline to be created when `frontend_build` does not appear. If the frontend build is present, the job still waits for the dependency per `needs` configuration. The aggregation script must handle missing frontend artifacts; an optional dependency does not automatically generate output files.

If a downstream job genuinely needs an upstream artifact, design rules so both appear together on relevant changes, or use `needs:optional` with explicit artifact checks. Do not set optional merely to hide a missing dependency without handling the corresponding output.

## 9. Combining `rules:changes` with `workflow:rules`

Job-level `rules:changes` decides which jobs are added to a pipeline. `workflow:rules` decides whether the pipeline itself is created. These two levels play distinct roles.

Example allowing pipeline creation on merge requests or branch pushes:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
```

Then each job uses `rules:changes` to filter by path. If `workflow` excludes MR pipelines, jobs with rules matching `merge_request_event` will never have a chance to run.

In a repository, both branch pipelines and MR pipelines can be created simultaneously for the same push unless `workflow:rules` is designed properly. Decide which pipeline type the team wants as the primary check pipeline, then configure `workflow` to avoid unnecessary duplicate runs. Do not eliminate MR pipelines just to reduce pipeline counts if your workflow requires pre-merge checks.

## 10. `rules:changes` does not replace release protection rules

Path filtering is a CI cost optimization technique, not an authorization mechanism. Do not use `changes` to decide who can publish images or deploy to production. Release jobs still need conditions based on pipeline source, protected branches/tags, protected environments, and properly scoped credentials.

Example of a production deploy job requiring both a protected ref and changed deployment paths:

```yaml
deploy_production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_TAG'
      changes:
        - deploy/**
        - infra/production/**
      when: manual
    - when: never
  script:
    - ./ci/deploy-production.sh
```

This example only illustrates combining ref conditions with paths. You must verify the diff context of tag pipelines and how GitLab evaluates `changes` for that source; for tag pipelines without a normal branch push diff, `changes` may always evaluate to true. Therefore, do not rely on `changes` to protect deployments. Security gates must reside in protected tags/environments and credential permissions; path filters are only an additional optimization condition.

## 11. Limits and behaviors to keep in mind

- A `rules:changes` block can contain multiple patterns; GitLab enforces limits on the number of patterns and matches to protect performance. For very large repositories, keep path lists concise and intentional.
- When the number of evaluated checks exceeds GitLab's threshold, patterns may be treated as matching to avoid skipping jobs. Thus, path filters should not be relied upon as an absolute guarantee that a job will never run when many changes occur.
- Patterns are matched against paths in the repository, not paths on the runner filesystem.
- `rules` stops at the first matching rule; rule ordering changes outcomes.
- Variables created by `script` cannot be used to decide `rules:changes` because rules are evaluated before jobs run.
- `rules:changes` does not analyze source code dependency graphs. The team must maintain the mapping between paths and jobs.
- Renaming or moving files can cause path filters to match in diffs; test rename and delete cases.

## 12. Testing path rules in merge requests

Before broad adoption, test representative change sets:

1. Edit only files in `frontend/`: frontend jobs run, backend jobs are skipped.
2. Edit only files in `backend/`: backend jobs run, frontend jobs are skipped.
3. Edit `shared/ui/`: frontend jobs and UI-dependent jobs run.
4. Edit `shared/contracts/`: every component consuming the contract runs.
5. Edit only documentation: unrelated application build/test jobs are skipped, unless the team requires separate doc checks.
6. Edit `.gitlab-ci.yml` or shared CI scripts: related pipeline configuration check jobs run.
7. Create a new branch and push for the first time: confirm default or `compare_to` behavior works as designed.
8. Trigger schedule/tag/web pipelines: confirm `if` restricts the right sources and does not trigger unintended jobs.

In a merge request, inspect the actual job list in the pipeline graph and why jobs were skipped. GitLab CI Lint can validate syntax and merged config, but you must run test pipelines with representative diffs to verify path-filtering logic.

## 13. Common errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Every job runs in an MR even though only one folder changed | Patterns are too broad or list includes a root file that always changes. | Inspect the diff and narrow patterns; keep only truly necessary shared dependencies. |
| Job does not run even though file was edited | Wrong path, missing shared folder, or an earlier rule matched `when: never`. | Check paths relative to repo root and `rules` order. |
| Job runs in schedule/tag even without changed files | `changes` lacks an appropriate push diff and evaluates to true. | Combine with `if: $CI_PIPELINE_SOURCE` or use `compare_to` properly. |
| Pushing a new branch runs all jobs | No previous commit to compare against. | Use `compare_to` against the default branch for feature branches. |
| Pipeline fails due to `needs` referencing a skipped job | Upstream job was excluded by path rules while dependency remained mandatory. | Synchronize rules or use `needs:optional: true` and handle missing artifacts. |
| MR pipeline does not appear | `workflow:rules` or pipeline config does not allow `merge_request_event`. | Add appropriate MR pipeline creation conditions. |
| Shared library changed, but consumer jobs did not run | Path-to-component mapping missed shared dependency. | Add shared paths to the rules of all consumers. |
| Duplicate branch and MR pipelines run | Workflow did not exclude redundant pipeline sources per team policy. | Design `workflow:rules` to select needed pipelines. |

## 14. Key takeaways

`rules:changes` lets GitLab create jobs only when relevant paths change, which is very helpful for monorepos with multiple applications and shared libraries. Understand the default diff by pipeline source: MRs compare against the target branch, branch pushes compare against the prior commit, while tags, schedules, and some other sources can cause `changes` to always evaluate to true. Combine `if` to constrain sources, use `compare_to` when a stable baseline is needed, maintain complete mappings for shared dependencies, and handle `needs` when upstream jobs may be skipped. Path filtering is a performance optimization; publish and deploy permissions must still be protected through separate ref, environment, and credential controls.
