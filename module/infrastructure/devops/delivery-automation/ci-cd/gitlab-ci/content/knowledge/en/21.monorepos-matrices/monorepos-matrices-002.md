# Splitting Configuration by Service or Module Group

In a monorepo, multiple services and modules live in the same repository. For example, a product might contain an API, a web frontend, a background worker, shared libraries, and deployment tools. If every job is placed in a single `.gitlab-ci.yml`, that file quickly becomes long, hard to review, and makes it difficult to tell which jobs belong to which service. Conversely, if each service has its own config without the root pipeline knowing how to connect them, the team ends up maintaining fragmented workflows.

GitLab CI/CD allows splitting configuration into multiple YAML files and loading them with `include`. You can combine this with `include:rules:changes` to load a service's configuration only when its files change. When you need to separate entire execution lifecycles into independent pipelines, you can use parent-child pipelines.

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners design pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. This lesson focuses on organizing configuration by service or module group, choosing the right splitting mechanism, and ensuring shared dependencies remain thoroughly tested.

## 1. Why split configuration by service or module?

Suppose a monorepo has the structure:

~~~text
product/
├── .gitlab-ci.yml
├── ci/
│   ├── shared/
│   │   ├── defaults.yml
│   │   └── templates.yml
│   └── services/
│       ├── api.yml
│       ├── web.yml
│       └── worker.yml
├── services/
│   ├── api/
│   ├── web/
│   └── worker/
├── libs/
│   ├── contracts/
│   └── ui-kit/
└── docs/
~~~

Each service has its own workflow:

- API uses Java and Gradle.
- Web uses Node.js and npm.
- Worker uses Python.
- Services share contracts or a UI library.
- All share common conventions for artifacts, security, and pipeline rules.

If all jobs reside in one file, the team has to manage multiple images, caches, scripts, and rules in the same configuration area. Changing how the API builds can make it harder for reviewers to see what affects web or worker.

Splitting configuration by service provides these benefits:

1. **Clear boundaries:** each file describes the jobs and dependencies of a single service or module.
2. **Easier reviews:** changes in `services/api` typically accompany `ci/services/api.yml`.
3. **Reusability:** shared templates live in `ci/shared/`, avoiding duplicated configuration.
4. **Selective execution:** changing one service does not require loading jobs for all other services.
5. **Controlled scaling:** adding a new service means adding a configuration file and declaring dependency relationships.

Splitting files does not automatically reduce job count or pipeline duration. To eliminate unrelated work, file organization must be paired with conditional loading or conditional job creation.

## 2. Two splitting approaches: include or child pipeline?

There are two primary levels of separation.

| Criterion | Multiple files via `include` | Parent-child pipeline |
| --- | --- | --- |
| Result | Files are merged into a single pipeline | Each child is a separate pipeline in the same project |
| Stages and DAG | Shares stage list and pipeline graph | Each child has its own stage list and graph |
| Orchestration | Jobs from different files can use `needs` directly if dependencies are valid | Uses trigger jobs and downstream pipeline mechanisms |
| Best suited for | Monorepos split into files for maintainability while keeping one shared pipeline | Services needing independent pipelines, separate graphs, or dynamically generated configs |
| Status | One overall pipeline | Parent can reflect child status if configured with the right strategy |
| Complexity | Lower | Higher; requires managing pipeline hierarchy and data passing |

Start with `include` if the primary goal is organizing configuration into files per service or module. Use child pipelines when services need clear execution boundaries, independent stages, or when the parent pipeline needs to trigger multiple separate workflows.

Both approaches can be combined: a child pipeline for the API can still use multiple `include` files to split its internal configuration.

## 3. How does `include` load and merge configuration?

The `include` keyword loads YAML configuration from other files. With `include:local`, files reside in the same repository and on the same branch as the file containing the include statement.

Example:

~~~yaml
include:
  - local: '/ci/shared/defaults.yml'
  - local: '/ci/services/api.yml'
  - local: '/ci/services/web.yml'
~~~

GitLab reads the included files, merges them in the order declared, and then merges the configuration in the root `.gitlab-ci.yml`. Included files are processed before the root file, regardless of where the `include` keyword appears in the YAML.

This merge behavior has important consequences:

- Maps/hashes are deep-merged across levels.
- If the same key has map values on both sides, GitLab continues merging the maps.
- If a duplicate key has a scalar or array value, the value merged later replaces the earlier one.
- The root `.gitlab-ci.yml` is merged after included files, so it can override included settings.

For example, a shared file declares:

~~~yaml
variables:
  LOG_LEVEL: "info"
  API_TIMEOUT: "30"

api:test:
  stage: test
  script:
    - ./scripts/test-api.sh
~~~

The root file can override one variable:

~~~yaml
include:
  - local: '/ci/services/api.yml'

variables:
  LOG_LEVEL: "debug"
~~~

After merging, `LOG_LEVEL` has the value `debug`, while `API_TIMEOUT` remains `30`.

### Avoiding job name collisions across services

Included files do not create separate namespaces. If both `api.yml` and `web.yml` define a job named `test`, GitLab treats them as the same job and merges their properties according to configuration merge rules. This can produce unexpected scripts, rules, or artifacts.

Prefix job names with the service name:

~~~yaml
api:test:
  stage: test
  script:
    - ./scripts/test-api.sh

web:test:
  stage: test
  script:
    - ./scripts/test-web.sh
~~~

Keep global keywords such as `stages`, `workflow`, and pipeline-wide variables in a single place with a clear owner—usually the root file or a dedicated common file. In particular, do not split `stages` into multiple arrays across included files expecting GitLab to concatenate them; arrays can be replaced during merging.

## 4. Designing a configuration directory layout by service

A scalable structure:

~~~text
.gitlab-ci.yml
ci/
├── shared/
│   ├── defaults.yml
│   ├── java.yml
│   ├── node.yml
│   └── security.yml
└── services/
    ├── api.yml
    ├── web.yml
    └── worker.yml
services/
├── api/
├── web/
└── worker/
libs/
├── contracts/
└── ui-kit/
~~~

Role of each area:

| Area | What to place there |
| --- | --- |
| `.gitlab-ci.yml` | `workflow`, stage order, include list, and repository-level pipeline policies |
| `ci/shared/` | Hidden jobs, default images, caches, environment setup scripts, and shared security config |
| `ci/services/api.yml` | Lint, test, build, package, and deploy jobs for the API |
| `ci/services/web.yml` | Lint, test, asset build, and package jobs for web |
| `ci/services/worker.yml` | Testing and packaging jobs for the worker |
| `services/` | Source code and resources for each service |
| `libs/` | Shared libraries; changes here can trigger multiple dependent services |

You do not need every directory shown. Organize around actual module boundaries and repository dependencies. A shared library might be owned by a separate team, yet pipelines of consuming services must still run checks when that library changes.

## 5. Using shared files for defaults and templates

Shared files can define base configurations that service files inherit via `extends`, or provide shared variables and scripts.

Example `ci/shared/defaults.yml`:

~~~yaml
variables:
  GIT_DEPTH: "20"

.java_job:
  image: eclipse-temurin:21-jdk
  before_script:
    - java -version
    - ./gradlew --version
  cache:
    key:
      files:
        - gradle/wrapper/gradle-wrapper.properties
    paths:
      - .gradle/wrapper/
      - .gradle/caches/

.node_job:
  image: node:22
  before_script:
    - node --version
  cache:
    key:
      files:
        - services/web/package-lock.json
    paths:
      - .npm/
~~~

The API service file can inherit the Java template:

~~~yaml
api:test:
  extends: .java_job
  stage: test
  script:
    - ./gradlew :services:api:test

api:package:
  extends: .java_job
  stage: package
  script:
    - ./gradlew :services:api:bootJar
  artifacts:
    paths:
      - services/api/build/libs/*.jar
    expire_in: 1 week
~~~

The web service file can inherit the Node template:

~~~yaml
web:test:
  extends: .node_job
  stage: test
  script:
    - npm ci --prefix services/web --cache .npm
    - npm --prefix services/web test

web:build:
  extends: .node_job
  stage: package
  script:
    - npm ci --prefix services/web --cache .npm
    - npm --prefix services/web run build
  artifacts:
    paths:
      - services/web/dist/
    expire_in: 1 week
~~~

These examples assume a Gradle root project with module `:services:api` and web having `package.json` inside `services/web`. Adjust tasks and paths to match your repository's actual build tools.

### Choosing what is global vs. what is a template

- Use `default` for default values that genuinely apply to almost all jobs.
- Use hidden jobs and `extends` for job groups sharing the same image, cache, or `before_script`.
- Use `!reference` when extracting a single keyword or array slice from another section.
- Use CI/CD inputs when a template requires typed parameters supplied by the caller.
- Keep service-specific logic inside that service's file.

Avoid stuffing everything into a single monolithic template controlled by dozens of flags. Templates with too many conditional branches are usually harder to understand than small templates organized by runtime or role.

## 6. Including service configuration only when relevant files change

In a monorepo, GitLab can use `include:rules` to load a configuration file only when conditions match. Supported subkeys include `rules:if`, `rules:exists`, and `rules:changes`.

Example root file:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

stages:
  - validate
  - test
  - package
  - deploy

include:
  - local: '/ci/shared/defaults.yml'

  - local: '/ci/services/api.yml'
    rules:
      - if: '$CI_COMMIT_TAG'
      - if: '$CI_PIPELINE_SOURCE == "schedule"'
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          paths:
            - 'services/api/**/*'
            - 'libs/contracts/**/*'
            - 'ci/services/api.yml'
            - 'ci/shared/**/*'
            - 'settings.gradle'
            - 'settings.gradle.kts'
            - 'build.gradle'
            - 'build.gradle.kts'
            - 'gradle.properties'
            - 'gradle/**/*'
      - if: '$CI_PIPELINE_SOURCE == "push"'
        changes:
          paths:
            - 'services/api/**/*'
            - 'libs/contracts/**/*'
            - 'ci/services/api.yml'
            - 'ci/shared/**/*'
            - 'settings.gradle'
            - 'settings.gradle.kts'
            - 'build.gradle'
            - 'build.gradle.kts'
            - 'gradle.properties'
            - 'gradle/**/*'

  - local: '/ci/services/web.yml'
    rules:
      - if: '$CI_COMMIT_TAG'
      - if: '$CI_PIPELINE_SOURCE == "schedule"'
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          paths:
            - 'services/web/**/*'
            - 'libs/ui-kit/**/*'
            - 'ci/services/web.yml'
            - 'ci/shared/**/*'
            - 'package-lock.json'
      - if: '$CI_PIPELINE_SOURCE == "push"'
        changes:
          paths:
            - 'services/web/**/*'
            - 'libs/ui-kit/**/*'
            - 'ci/services/web.yml'
            - 'ci/shared/**/*'
            - 'package-lock.json'
~~~

How it works:

- The shared file is always included.
- The API config is loaded if a tag pipeline or scheduled pipeline runs, or if a merge request/push contains changes belonging to the API or its dependencies.
- The web config is loaded following the same principle.
- On tags or schedules, the example intentionally loads all service configs to run full checks.
- For merge requests and pushes on branches with history, only configs of services with matching paths are loaded. On a new branch, `rules:changes` may evaluate to true for every service include because there is no push diff to compare against; see the limitations section below.

Inside each service file, jobs can still use their own `rules` to restrict deployment, such as deploying only from the default branch. Include conditions determine which services appear in the pipeline; job rules determine when each job of that service runs.

### Why must shared libraries be added to the path list?

If the API depends on `libs/contracts`, changes in that library can break API compilation or tests. If the path list only includes `services/api/**/*`, the API pipeline will be skipped even though the API's inputs changed.

Map dependencies for each service:

| Service | Service path | Dependencies that can trigger it |
| --- | --- | --- |
| API | `services/api/**/*` | `libs/contracts/**/*`, Gradle root files, Java templates |
| Web | `services/web/**/*` | `libs/ui-kit/**/*`, root lockfile, Node templates |
| Worker | `services/worker/**/*` | `libs/contracts/**/*`, Python shared package, shared CI scripts |

Include the service's own CI config file in its path list so modifying `ci/services/api.yml` alone also creates a pipeline to validate the new configuration. If a root build file affects multiple services, add it to the path list of all affected services.

## 7. Understanding `rules:changes` and path filtering limitations

`rules:changes` checks changed files and returns true if **at least one** path matches. It is a logical OR, not a requirement that every path changes together.

Key rules to remember:

- Use paths relative to the repository root.
- Do not add `./`, double slashes, or shell-relative paths.
- You can use `*` and `**` to match files or subdirectories.
- Patterns starting with `*` should be enclosed in double quotes.
- Each `rules:changes` supports a maximum of 50 paths/patterns.
- After 50,000 checks, glob patterns are treated as matching to protect performance.
- On new-branch pipelines or pipelines not tied to a Git push event—such as tags, schedules, and manual runs—`rules:changes` may always evaluate to true if `compare_to` is not specified.

In the previous example, schedules and tags were handled explicitly with separate rules to load all service configs. This avoids relying on the default behavior of `changes` for non-push pipelines.

If you need to run a web/manual pipeline only for changed files, design `include:rules` and the comparison ref appropriately. Do not assume a path-based rule written for merge requests/pushes will behave as expected on schedules or manual pipelines.

### Combining `if` and `changes`

When `if` and `changes` are placed together in a single rule, both conditions must hold:

~~~yaml
include:
  - local: '/ci/services/api.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          paths:
            - 'services/api/**/*'
            - 'libs/contracts/**/*'
~~~

This rule includes the API config only when the pipeline is a merge request pipeline **and** at least one path matches. Other rules in the same list are evaluated in order; the first matching rule decides the outcome.

Do not use path filtering as a security boundary or the sole protection for releases. A file path does not replace protected branches, protected environments, approvals, or Runner permissions.

## 8. Complete example: one shared pipeline for API and web

With the `include` structure, jobs from API and web are merged into a single pipeline. The root file defines stages once:

~~~yaml
stages:
  - validate
  - test
  - package
  - deploy
~~~

File `ci/services/api.yml`:

~~~yaml
api:validate:
  extends: .java_job
  stage: validate
  script:
    - ./gradlew :services:api:check

api:package:
  extends: .java_job
  stage: package
  script:
    - ./gradlew :services:api:bootJar
  artifacts:
    paths:
      - services/api/build/libs/*.jar
    expire_in: 7 days

api:deploy-staging:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  needs:
    - job: api:package
      artifacts: true
  script:
    - ./scripts/deploy-api.sh services/api/build/libs/
~~~

The `bootJar` task is typically provided by the Spring Boot Gradle plugin. For Java applications not using Spring Boot, replace it with `jar` or the module's actual packaging task.

File `ci/services/web.yml`:

~~~yaml
web:validate:
  extends: .node_job
  stage: validate
  script:
    - npm ci --prefix services/web --cache .npm
    - npm --prefix services/web run lint

web:test:
  extends: .node_job
  stage: test
  script:
    - npm ci --prefix services/web --cache .npm
    - npm --prefix services/web test

web:package:
  extends: .node_job
  stage: package
  script:
    - npm ci --prefix services/web --cache .npm
    - npm --prefix services/web run build
  artifacts:
    paths:
      - services/web/dist/
    expire_in: 7 days

web:deploy-staging:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  needs:
    - job: web:package
      artifacts: true
  script:
    - ./scripts/deploy-web.sh services/web/dist/
~~~

If only the API changes, the API file is included and API jobs appear. If only web changes, web jobs appear. If a shared library changes, both configuration files are included according to the dependency map.

API and web jobs share the stage list but can run in parallel within the same stage if no blocking dependencies exist. Deploy jobs only appear on the default branch and only download artifacts from their corresponding package job.

This example uses illustrative deployment scripts; real projects need proper environment, credential, and approval configurations. Never let production deploy jobs run in every merge request pipeline.

## 9. When should you use parent-child pipelines?

If you want each service to have its own pipeline graph, you can use parent-child pipelines. The parent pipeline has one trigger job per service. When a path changes, the corresponding trigger creates a child pipeline in the same project, ref, and commit SHA.

Example root file:

~~~yaml
stages:
  - fanout

api_pipeline:
  stage: fanout
  trigger:
    include:
      - local: '/services/api/.gitlab-ci.yml'
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - 'services/api/**/*'
          - 'libs/contracts/**/*'
          - 'services/api/.gitlab-ci.yml'
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        paths:
          - 'services/api/**/*'
          - 'libs/contracts/**/*'
          - 'services/api/.gitlab-ci.yml'

web_pipeline:
  stage: fanout
  trigger:
    include:
      - local: '/services/web/.gitlab-ci.yml'
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - 'services/web/**/*'
          - 'libs/ui-kit/**/*'
          - 'services/web/.gitlab-ci.yml'
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        paths:
          - 'services/web/**/*'
          - 'libs/ui-kit/**/*'
          - 'services/web/.gitlab-ci.yml'
~~~

The API's child pipeline can define its own stages:

~~~yaml
stages:
  - validate
  - test
  - package

api:validate:
  stage: validate
  script:
    - ./gradlew :services:api:check

api:test:
  stage: test
  script:
    - ./gradlew :services:api:test

api:package:
  stage: package
  script:
    - ./gradlew :services:api:bootJar
  artifacts:
    paths:
      - services/api/build/libs/*.jar
~~~

With `strategy: mirror`, the trigger job reflects the status of the downstream pipeline. If you omit the strategy, the trigger job can succeed immediately after creating the child pipeline without waiting for all child jobs to finish; the parent pipeline would then fail to reflect the service's full test results.

Trigger jobs do not use a Runner. GitLab creates the child pipeline based on the specified configuration file. If a trigger job stays pending for too long, check GitLab's ability to create pipelines, access permissions to the included file, and the child configuration.

### `CI_PIPELINE_SOURCE` inside a child pipeline

In a child pipeline, `CI_PIPELINE_SOURCE` has the value `parent_pipeline`, not `merge_request_event`. Therefore, if the child is created from a merge request pipeline, do not use the following condition inside the child:

~~~yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

Instead, you can use:

~~~yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
~~~

Or if a job should run only when the parent pipeline has a merge request context:

~~~yaml
rules:
  - if: '$CI_MERGE_REQUEST_ID'
~~~

`CI_MERGE_REQUEST_*` variables from a parent merge request pipeline are passed down to the child pipeline. This allows the child to know it was triggered from a merge request even though `CI_PIPELINE_SOURCE` has changed to `parent_pipeline`.

Parent-child pipelines can be nested up to two child levels deep. One parent can create multiple child pipelines at the same level. If the system requires more layers or pipelines in another project, consider an appropriate downstream pipeline architecture.

## 10. Split by module or by service?

Not every directory needs its own pipeline. Choose boundaries based on how code is built, tested, released, and owned.

| Boundary | When appropriate | Example |
| --- | --- | --- |
| By service | Service has independent build, test, artifacts, and deploy | API, web, worker |
| By module group | Multiple modules share a runtime or lifecycle | Gradle modules inside a backend |
| By shared library | Library has separate tests and releases | contracts, UI kit, shared SDK |
| By platform | Same codebase built for multiple runtimes/OSes | Linux package, Windows package, mobile targets |
| By environment | Deployment workflows differ | staging, production |

If multiple modules are always built and released together, you can group them into one configuration file rather than creating many tiny pipelines. If a module is used by multiple services, place it in the dependency map and run tests for relevant consumers when it changes.

Do not mechanically create a separate pipeline for every directory. Too many small child pipelines complicate the pipeline graph, increase startup overhead, and make tracking results harder.

## 11. When is a dynamic child pipeline needed?

With a small number of services and a stable structure, static `include` or static child pipelines are usually easier to review and predict.

Dynamic child pipelines are useful when the list of modules to build is determined at pipeline runtime, for example:

- A tool analyzes the dependency graph and finds affected modules.
- A list of architectures or targets is generated from a manifest.
- The number of packages to build varies with product configuration.
- Matrix jobs need to be generated from input data instead of hand-written.

Basic workflow:

1. A job analyzes the repository or dependency graph.
2. The job generates a YAML file containing the child pipeline configuration.
3. The job saves that YAML as an artifact.
4. A trigger job uses `trigger:include:artifact` to load the generated YAML.
5. GitLab creates a child pipeline from the configuration in the artifact.

Skeleton example:

~~~yaml
generate_service_pipeline:
  stage: validate
  script:
    - ./scripts/generate-ci-config.sh > generated-services.yml
  artifacts:
    paths:
      - generated-services.yml

run_generated_services:
  stage: test
  trigger:
    include:
      - artifact: generated-services.yml
        job: generate_service_pipeline
    strategy: mirror
~~~

The YAML generator script must produce valid configuration and include only verified modules. The YAML artifact must stay within instance size limits. Inside a dynamic child pipeline configuration, CI/CD variables cannot be used in `include`; design the generated configuration within those constraints.

Do not use a dynamic child pipeline just to avoid writing a few `include` lines. It fits when the set of jobs genuinely depends on data computed at runtime.

## 12. Managing dependencies between services and configuration files

Splitting files by service is only accurate when the team understands dependencies between them. A change in a library or root config can affect multiple services simultaneously.

Maintain a repository-level dependency map:

~~~text
libs/contracts
   ├── services/api
   └── services/worker

libs/ui-kit
   └── services/web

ci/shared/defaults.yml
   ├── services/api
   ├── services/web
   └── services/worker
~~~

From the dependency map, build the path list for each service. For example, changing `libs/contracts` must trigger both API and worker; changing `libs/ui-kit` only needs to trigger web if there are no other consumers.

For build tools with a dependency graph, you can use the build tool to determine affected modules. However, GitLab's path filtering only sees changed files and configured patterns; it does not understand Maven, Gradle, npm, or Bazel dependency graphs on its own.

When dependencies are complex, consider:

- A script that inspects the dependency graph and generates a dynamic child pipeline.
- A shared job that runs library tests and then triggers relevant consumers.
- Running the full pipeline when changes occur in build roots, lockfiles, or dependency catalogs.
- Keeping a periodic full validation schedule to catch missing path mappings.

## 13. Operational rules and limits of `include`

Several technical points must be accounted for when splitting across multiple files:

**Include paths**

- `include:local` uses paths from the repository root, starting with `/` or in short form.
- Files must have a `.yml` or `.yaml` extension.
- Local files must exist on the same branch as the configuration file doing the include.
- Wildcards `*` and `**` can be used, but only when all matched files truly need to be loaded.

**Order and snapshots**

- GitLab resolves includes when the pipeline is created and stores a configuration snapshot for that pipeline.
- Retrying a job uses the configuration resolved at pipeline creation time.
- If an included file changes, a new pipeline must be created to pick up the updated configuration.

**Quantity limits**

- By default, a maximum of 150 included files per pipeline, including nested includes.
- GitLab Self-Managed can adjust this limit.
- Avoid circular includes, such as file A including B and B including A.

**Variable limits**

- Includes are resolved before jobs run, so variables created in a job script cannot be used to choose included files.
- Only certain predefined variables and CI/CD variables are supported in `include`.
- Do not use job variables or global `variables` to construct arbitrary include paths.

These rules are also why you should keep the root file readable, the include list explicit, and avoid deeply nested include structures.

## 14. Common errors when splitting configuration

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Service jobs do not appear | Path list is missing directories, shared files, or the service's config file | Compare the dependency map against `rules:changes`; add paths that truly affect the service. |
| All services run when only one service is edited | Service config is included unconditionally or rule paths are too broad | Use `include:rules:changes` and narrow the path list. |
| Scheduled/tag pipeline is missing jobs | Relying on `rules:changes` without handling non-push pipelines | Add explicit rules for schedule/tag or use `compare_to` where appropriate. |
| Empty pipeline after includes are skipped | No always-present job exists and no paths match | Add a repository check job or configure paths for valid changes; define a policy for docs-only changes. |
| API and web jobs get merged unexpectedly | Two included files declare the same job name | Prefix job names with the service name and check Full configuration. |
| Stage does not exist | Service file uses a stage not declared in the final stage list | Manage `stages` in one place and verify each service's stage names. |
| Script or rules get overwritten | Two files define the same job or the same array keyword | Understand merge rules; avoid duplicate names and let one file own necessary arrays. |
| `include:local` reports file not found | Wrong path, file not yet on branch, or wrong path for nested include | Use root-relative paths, check same branch, and verify where includes resolve. |
| Child pipeline does not propagate failure to parent | Trigger job lacks the appropriate strategy | Use `strategy: mirror` when the parent must wait and reflect child status. |
| Jobs in child do not run for MRs | Checking `CI_PIPELINE_SOURCE == "merge_request_event"` inside child | Use `parent_pipeline` or `CI_MERGE_REQUEST_ID`. |
| Pipeline has too many includes | Nested includes or wildcards loading too many files | Reduce includes, eliminate cycles, and organize shared config into clear layers. |
| Included file changed but retried job uses old config | Pipeline uses the config snapshot from creation time | Create a new pipeline to re-resolve includes. |

When debugging, use **CI Lint** and **Pipeline Editor > Full configuration** to view the configuration after includes and merging. Inspect the pipeline graph to confirm which jobs were created, which were excluded by rules, and which dependencies are blocking.

## 15. Design checklist for service or module configuration

- [ ] Service/module boundaries are defined by lifecycle and ownership.
- [ ] Root `.gitlab-ci.yml` holds only workflow, stage list, and entry points.
- [ ] Shared files contain only defaults/templates genuinely shared across services.
- [ ] Each service has its own configuration file with job names that do not collide with other services.
- [ ] Stages are managed centrally and exist in the final merged configuration.
- [ ] A clear choice has been made between shared `include` and parent-child pipelines.
- [ ] If using `include`, merge order and array replacement behavior are understood.
- [ ] If using `include:rules:changes`, path lists cover source code, build files, config files, and shared dependencies.
- [ ] Schedules, tags, new branches, and manual pipelines are handled per policy.
- [ ] The 50 path/pattern limit and behavior after 50,000 checks have been reviewed.
- [ ] Docs-only or non-service changes have an explicit handling rule.
- [ ] If using child pipelines, `strategy: mirror` is configured where status propagation is required.
- [ ] Child pipelines use `parent_pipeline` or `CI_MERGE_REQUEST_ID` to detect MR context.
- [ ] Secrets are not passed via variables or logs in an unsafe manner.
- [ ] CI Lint has been run and Full configuration inspected.
- [ ] Changes to individual services, shared libraries, root build files, and CI config files have been tested.
- [ ] A full validation schedule exists to catch missed dependency paths.

## 16. References

- [Use CI/CD configuration from other files](https://docs.gitlab.com/ci/yaml/includes/) — multiple includes, conditional includes, configuration merging, and local includes.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — `include`, `rules:changes`, `workflow`, `trigger`, and configuration limits.
- [Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/) — parent-child pipelines, triggers, dynamic child pipelines, and passing context.
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — job creation conditions, path filtering, and avoiding duplicate pipelines.
- [Pipeline editor](https://docs.gitlab.com/ci/pipeline_editor/) — validating configuration and viewing Full configuration after merging.
