# `rules:changes` and Limitations in Detecting Indirect Impact

## Objectives

After this lesson, you will be able to use `rules:changes` to create jobs only for monorepo components relevant to the modified files, while recognizing impacts that GitLab cannot infer from file paths. You will learn how to declare shared dependencies, handle lock files and root configurations, choose a baseline with `compare_to`, and know when a dependency graph analysis step is needed to generate pipelines scoped to the actual impact.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. A monorepo can contain multiple applications and shared packages. A change in a foundational package can affect many applications even though the application directories themselves did not change. For a pipeline to be both economical and reliable, you must distinguish direct path matching from dependency relationship analysis.

## What does `rules:changes` detect?

`rules:changes` checks whether any file in the diff matches one or more declared paths. It operates on the list of changed paths within the pipeline's comparison scope.

For example, consider a monorepo with the structure:

```text
.
├── apps/
│   ├── api/
│   └── web/
├── packages/
│   ├── auth/
│   ├── contracts/
│   └── ui/
├── package.json
├── package-lock.json
└── .gitlab-ci.yml
```

The API test job can be configured to run only when API code or packages used by the API change:

```yaml
api_tests:
  stage: test
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "apps/api/**/*"
          - "packages/auth/**/*"
          - "packages/contracts/**/*"
          - "package.json"
          - "package-lock.json"
          - "tsconfig.base.json"
          - "ci/api/**/*"
    - when: never
  script:
    - npm ci
    - npm run test --workspace=apps/api
```

Within the `paths` list, paths are combined using OR logic: only one path needs to match for the `changes` condition to be true. Within the same rule, both `if` and `changes` must be true. GitLab evaluates rules from top to bottom and uses the first matching rule.

This example states that the API needs to be tested when the API directory, a listed dependent package, or relevant build configuration changes. GitLab does not automatically know which packages the API imports; the path list encodes the dependency knowledge that the team has put into the configuration.

## Diff scope depends on pipeline type

The same `rules:changes` declaration can produce different results depending on the pipeline source:

| Pipeline type | Default comparison scope |
| --- | --- |
| Merge request pipeline | Changes on the source branch compared to the target branch of the merge request. |
| Branch pipeline from push | Current commit compared to the previous commit on the branch. |
| New branch pipeline | No previous commit on the branch to compare against; `changes` evaluates to true by default. |
| Pipelines not tied to a push event, such as schedule, web, API, or tag | No corresponding default push diff; `changes` evaluates to true by default. |

As a result, a job can be added to a scheduled pipeline even when no relevant files changed recently. If you want to compare against a specific baseline, use `compare_to`.

Example of a feature branch comparing against the default branch:

```yaml
api_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - "apps/api/**/*"
          - "packages/auth/**/*"
          - "packages/contracts/**/*"
          - "package-lock.json"
    - when: never
  script:
    - npm ci
    - npm run test --workspace=apps/api
```

With this configuration, the job is added only when the pipeline is a push on a branch other than the default branch and the diff between the current branch and `main` has at least one matching path. If your project uses a different default branch name, replace `refs/heads/main` with the appropriate ref. You can use a branch, tag, or commit SHA as the baseline.

In standard merge requests, the default comparison against the target branch is usually sufficient. Use `compare_to` when you want to intentionally change the baseline, such as checking a new branch or a schedule on a `nightly` branch against `main`.

## Important limitation: direct paths are not a dependency graph

`rules:changes` does not read source code to analyze imports, does not understand which package calls which package, and does not trace transitive dependencies. It only checks path names in the diff.

Suppose the monorepo dependency graph is:

```mermaid
flowchart TD
    API[apps/api] --> AUTH[packages/auth]
    AUTH --> CONTRACTS[packages/contracts]
    WEB[apps/web] --> UI[packages/ui]
    UI --> CONTRACTS
```

When `packages/contracts` changes, the impact can propagate through `packages/auth` to the API and through `packages/ui` to Web. However, if the `api_tests` job only watches `apps/api/**/*`, GitLab will not know the API is affected. The `apps/api` directory did not change, so the job may be skipped even though the API is no longer compatible with the new contract.

This is the limitation in detecting indirect impact: GitLab does not automatically infer relationships between changed files and consumers. Without declaring shared dependency paths, the pipeline can miss required tests.

## Declaring shared dependencies per consumer

A straightforward approach is to map shared packages and add their paths to `changes` for every relevant consumer.

Example:

| Changed component | Jobs to run | Reason |
| --- | --- | --- |
| `apps/api/**/*` | `api_tests` | API code changed directly. |
| `packages/auth/**/*` | `api_tests` | API uses the auth package. |
| `packages/contracts/**/*` | `api_tests`, `web_tests` | Both API and Web depend on contracts. |
| `packages/ui/**/*` | `web_tests` | Web uses the UI package. |
| `package-lock.json` | Relevant Node.js jobs | Workspace dependency resolution may have changed. |
| `.gitlab-ci.yml`, `ci/**/*`, `tsconfig.base.json` | Jobs affected by config | Build or test behavior may change even if app code did not. |

The Web job can be declared as:

```yaml
web_tests:
  stage: test
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "apps/web/**/*"
          - "packages/ui/**/*"
          - "packages/contracts/**/*"
          - "package.json"
          - "package-lock.json"
          - "tsconfig.base.json"
          - "ci/web/**/*"
    - when: never
  script:
    - npm ci
    - npm run test --workspace=apps/web
```

The `packages/contracts/**/*` path is listed in both jobs because both API and Web depend on that package. When the package changes, both jobs are created. When only `packages/ui/**/*` changes, only the Web job matches.

This approach is easy to understand and works well for small monorepos or dependency maps that rarely change. The trade-off is that the team must maintain the path lists. When dependency relationships become complex or change frequently, manual lists can fall out of date.

## Do not forget root files and repository-wide configs

Some files located at the root can affect multiple applications even though they are not inside those applications' directories:

- `package.json`, `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, or shared lock files.
- `pom.xml`, `build.gradle`, `settings.gradle`, or Java workspace dependency version catalogs.
- `tsconfig.base.json`, shared bundler, compiler, or lint configurations.
- Base Dockerfiles, build scripts, test scripts, and CI configuration files.
- Shared include files, templates, or components inherited by jobs.
- Code generators, schemas, API contracts, or protocol definition files.

If a file can change how multiple components build or test, add it to the `changes` list of the relevant consumers or create a general rule to run the necessary checks.

For example, changing `package-lock.json` can alter dependencies across the entire workspace. If both API and Web jobs install from the root lock file, both must be considered even if only one package's version changed in the lock file.

## Pattern limits and evaluation cost

`rules:changes` has limits designed to control evaluation cost:

- Each `rules:changes` section supports a maximum of 50 patterns.
- GitLab limits the number of path matching checks; when checks exceed 50,000, glob patterns are treated as matching to prevent unbounded evaluation cost.
- A broad glob like `**/*` can cause more jobs to run than expected.

In large monorepos, the number of changed files multiplied by the number of patterns can grow quickly. When the check threshold is exceeded, globs may be treated as matching and create extra jobs. This is a performance fallback behavior, not evidence that every component is actually affected.

To manage limits:

- Use meaningful directory globs instead of listing hundreds of individual files.
- Split path lists by consumer and area of responsibility.
- Restrict `**/*` patterns on jobs that only need to verify a slice of the repository.
- If there are too many dependency relationships, move impact analysis to a dependency graph tool instead of stuffing every path into YAML.
- Monitor the number of jobs created and pipeline duration after changing patterns.

## Job matrices do not analyze dependencies automatically

`parallel:matrix` helps run multiple variants of the same job, such as multiple runtime or database versions. However, a matrix does not automatically know which components are affected.

Example:

```yaml
api_tests:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
        DATABASE: ["postgres16", "postgres17"]
  image: "node:$NODE_VERSION-alpine"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "apps/api/**/*"
          - "packages/auth/**/*"
          - "packages/contracts/**/*"
    - when: never
  script:
    - ./ci/test-api.sh "$NODE_VERSION" "$DATABASE"
```

In this example, if a path matches, GitLab creates all matrix variants of the job. Here `rules:changes` does not tailor a matrix per affected package; every variant of the job shares the same path condition.

If you want to run a matrix only for components that are genuinely affected, split jobs by component with separate paths or use a dependency graph analysis step to generate the required job list.

## Using a dependency graph to detect transitive impact

In a large monorepo, the build tool or workspace manager can know dependency relationships between apps and packages. An impact analysis step can:

1. Obtain the list of changed files in the merge request or between the current commit and a baseline.
2. Identify the component owning each changed file.
3. Query the reverse dependency graph to find direct consumers.
4. Continue walking up the reversed graph to find transitive consumers.
5. Add shared components and root configurations with broad impact.
6. Generate the job list or child pipeline for the affected components.

For example, if `packages/contracts` changes, the tool can determine that `packages/auth` and `packages/ui` depend on it, and then identify `apps/api` and `apps/web` as consumers that need verification.

Tools like Nx, Turborepo, Bazel, or custom scripts can assist with affected-target analysis depending on the ecosystem and how the repository declares dependencies. The tool must be configured to understand static dependencies, generated code, shared configuration, and relationships not directly expressed in source imports.

### Generating a dynamic child pipeline from impact analysis results

An advanced pattern is running an analyzer in the parent pipeline and generating a child pipeline YAML containing only jobs for affected components:

```yaml
stages:
  - prepare
  - test

generate_affected_config:
  stage: prepare
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - npm ci
    - ./ci/generate-affected-pipeline.sh > child-pipeline.yml
    - test -s child-pipeline.yml
  artifacts:
    paths:
      - child-pipeline.yml

run_affected_pipeline:
  stage: test
  needs:
    - job: generate_affected_config
      artifacts: true
  trigger:
    include:
      - artifact: child-pipeline.yml
        job: generate_affected_config
```

`generate-affected-pipeline.sh` must analyze the diff and dependency graph and then emit a valid YAML file. The file can contain `api_tests`, `web_tests`, or the corresponding package jobs. If no component is affected, the script still needs to produce a valid child pipeline configuration per repository policy, such as a job reporting that no component requires testing.

The analyzer job must run in every merge request where repository policy requires impact analysis. If `rules:changes` on the analyzer itself is too narrow, the impact detection step itself could be skipped. A safe choice is to run the analyzer on every MR or use a path set covering all source code, dependency manifests, and configurations that could have an impact.

A child pipeline has `CI_PIPELINE_SOURCE` set to `parent_pipeline`. This is not a regular push pipeline; you should not rely on default `rules:changes` inside the child pipeline to decide which components to run. Have the analyzer generate the exact list of jobs in the dynamic YAML, or explicitly pass required details and choose an intentional baseline.

Dynamic child pipelines add configuration complexity and must be tested like source code. Ensure the generator cannot skip required tests due to an analysis error, and have a fallback to run full tests whenever the affected scope cannot be determined.

## Avoiding missed checks when impact cannot be determined

In CI systems, false negatives are usually more dangerous than false positives:

- **False positive:** a job runs even though the component is not actually affected; the pipeline is slower, but checks still run.
- **False negative:** a job does not run even though the component is affected; bugs can slip through the merge request.

When the dependency graph is incomplete, involves generated code, dynamic plugins, or shared configs that are hard to trace, expand the check scope or run all related tests. Never exclude a job just because the analyzer could not find a link if the input data is incomplete.

Cases where you should fall back to full validation:

- A root dependency manifest or lock file changes.
- Build tools, compilers, plugins, or shared scripts change.
- Schemas, API contracts, or code-generation files change.
- CI configuration or shared templates change.
- The analyzer fails to obtain the merge base or cannot read the dependency graph.
- Changes occur at the root whose impact scope the team has not yet classified.

## Common troubleshooting

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| API tests do not run when a shared package changes | Package path is missing from the API job's `changes`. | Review the reverse dependency map and add the related package path. |
| All jobs run after a small change | Glob is too broad, root lock/config changed, or 50,000-check threshold exceeded. | Inspect the diff, patterns, and job trace; narrow globs when safe. |
| Schedule always creates jobs even with no changes | Pipeline has no default push diff. | Use `compare_to` with an appropriate baseline. |
| New branch always runs `changes` jobs | No previous commit to compare against. | Use `compare_to` if you want to compare against the default branch. |
| Job is skipped even though indirect dependency changed | GitLab only matches paths, not the dependency graph. | Add shared dependency paths or use an impact analyzer. |
| Matrix runs all variants even though only one component changed | Matrix instances share the same `rules:changes` condition. | Split jobs by component or generate a dynamic child pipeline for affected targets. |
| Child pipeline skips checks or runs wrong jobs | Generator computed wrong affected set or child pipeline relies on default `changes`. | Test the generator, inspect the YAML artifact, and generate jobs directly from the affected set. |
| Pipeline fails to create due to too many patterns | A `rules:changes` section exceeds the pattern limit. | Group paths using meaningful globs or switch to impact analysis. |

When investigating, record the pipeline type, baseline, list of changed paths, which patterns matched, and the dependency graph used. This helps distinguish whether the bug is due to diff context, missing path declarations, or faulty analyzer logic.

## Hands-on exercise

1. Create a test monorepo with `apps/api`, `apps/web`, `packages/auth`, `packages/contracts`, and `packages/ui`.
2. Write out the dependency table: API uses auth and contracts; Web uses UI and contracts.
3. Create `api_tests` and `web_tests` with `rules:changes`; add shared package paths to the appropriate consumers.
4. Change only `packages/ui`; confirm only Web tests are created.
5. Change `packages/contracts`; confirm both API and Web tests are created.
6. Change the lock file or root build config; confirm relevant jobs run per your full validation policy.
7. Test a new branch and a schedule; use `compare_to` to choose an explicit baseline.
8. Create a matrix job and observe all variants being created together when the path condition matches.
9. If a dependency graph tool is available, write an analyzer that generates a dynamic child pipeline and compare affected jobs against manual path declarations.
10. Intentionally omit a shared dependency from the path list, observe the false negative, and then update the rule or analyzer to fix it.

Upon completion, you can use `rules:changes` to filter jobs by path and understand the limitations of path-based filtering. For transitive dependencies, maintain a per-consumer path map or use dependency-graph-based impact analysis; when uncertain, widen testing to avoid missing impactful changes.
