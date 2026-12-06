# Passing artifacts between jobs and preventing unnecessary downloads

In a GitLab CI/CD pipeline, a build job often produces files needed by test, package, or deploy jobs. GitLab Job Artifacts allow saving those files alongside the job and passing them to subsequent jobs. However, by default, a job in a later stage downloads artifacts from all jobs in all earlier stages. In pipelines with multiple build branches or large output files, this default behavior can increase download time, storage usage, and the risk of files overwriting one another.

In module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, learners design pipelines with `.gitlab-ci.yml` to automate building, testing, packaging, and deploying. This lesson explains how to create artifacts, pass the right outputs between jobs, choose between `dependencies` and `needs:artifacts`, and reduce unnecessary data downloads.

## 1. What is a Job Artifact?

A Job Artifact is an archive containing files or directories produced by a job and stored by GitLab after the job completes. For example:

- A build job produces executable files, a `dist/` directory, or an image archive.
- A test job produces JUnit reports, logs, or coverage results.
- A package job creates an installer package that the deploy job needs to download.
- A scan job creates a security report for GitLab to display in the pipeline or merge request.

Artifacts are suited for outputs tied to a specific pipeline, commit, or run. Subsequent jobs in the same pipeline can download artifacts from earlier jobs for further processing.

Simple example:

```yaml
build_app:
  stage: build
  script:
    - mkdir -p dist
    - ./scripts/build.sh --output dist/
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

test_app:
  stage: test
  script:
    - ./scripts/test-built-app.sh dist/
```

The `build_app` job declares `artifacts:paths` so GitLab saves the `dist/` directory. When `test_app` runs in a later stage, GitLab downloads the build job's artifact and extracts it into the test job's working directory.

An artifact is not a copy of the entire workspace. Only paths declared in `artifacts:paths` are included in the archive, along with report types separately declared via `artifacts:reports`.

## 2. Declaring artifacts properly

### Choosing paths to save

`artifacts:paths` accepts a list of files or directories relative to the repository root directory. Wildcards can be used to select multiple files.

```yaml
package_app:
  stage: package
  script:
    - ./scripts/package.sh
  artifacts:
    paths:
      - dist/
      - reports/package-summary.json
      - "*.tar.gz"
```

Important notes:

- Paths must reside within the project workspace; do not use absolute paths on the Runner machine or point outside the repository.
- Include only files in the archive that later jobs or users genuinely need.
- Globs can be used to select multiple files, but keep their scope narrow to avoid packaging temporary logs, cache files, or unnecessarily large data.
- If `artifacts:name` is omitted, the downloaded archive defaults to `artifacts.zip`.

### Naming artifacts

You can name the archive using `artifacts:name`. CI/CD variables are supported in artifact names and paths.

```yaml
build:
  stage: build
  script:
    - ./scripts/build.sh
  artifacts:
    name: "build-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
```

Use `CI_COMMIT_REF_SLUG` when branch names contain slashes, such as `feature/payment`. This variable converts the ref name into a format safer for filenames. Combining it with the commit SHA helps distinguish artifacts across builds.

### Excluding unnecessary files

Use `artifacts:exclude` to omit files from the archive:

```yaml
build:
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/
    exclude:
      - dist/**/*.map
      - dist/tmp/**/*
```

`exclude` does not search recursively from a bare directory name alone. To exclude contents inside a subdirectory, declare a glob matching files inside it such as `dist/tmp/**/*`. Avoid using `artifacts:untracked: true` if the workspace has many temporary files or uncontrolled data; this option adds files untracked by Git into the archive.

### Retention duration

`artifacts:expire_in` sets how long GitLab keeps artifacts before deleting them:

```yaml
artifacts:
  paths:
    - dist/
  expire_in: 1 week
```

If `expire_in` is not declared, GitLab uses the default expiration setting at the instance level. Default values may differ between GitLab.com and GitLab Self-Managed.

By default, GitLab keeps artifacts from the latest pipeline on each ref and the latest successful pipeline if that is a different pipeline, regardless of `expire_in`. Therefore, setting a short expiration does not mean every artifact will be deleted immediately after that duration. For projects with many jobs or large archives, check the keep-latest artifact setting and actual storage usage.

### Choosing upload conditions

Regular artifacts are only uploaded when a job succeeds (`on_success`). You can change this behavior with `artifacts:when`:

```yaml
diagnostic_log:
  stage: test
  script:
    - ./scripts/test.sh > test.log 2>&1
  artifacts:
    when: on_failure
    paths:
      - test.log
    expire_in: 3 days
```

- `on_success`: upload only when the job succeeds; this is the default value.
- `on_failure`: upload only when the job fails, suitable for diagnostic logs.
- `always`: upload regular artifacts regardless of job status, useful when inspecting outputs from a failing run.

Files declared with `artifacts:reports` are uploaded regardless of whether the job succeeds or fails. If you also want to download the report file as a regular file, add it to `artifacts:paths` and choose `when: always` if you need to keep it when the job fails.

## 3. Default artifact download behavior across stages

If a job does not declare `dependencies` or `needs`, GitLab downloads all artifacts from jobs in all earlier stages by default. Artifacts are extracted into the receiving job's working directory.

Example:

```yaml
stages:
  - build
  - test
  - deploy

build_api:
  stage: build
  script:
    - ./scripts/build-api.sh
  artifacts:
    paths:
      - dist/api/

build_web:
  stage: build
  script:
    - ./scripts/build-web.sh
  artifacts:
    paths:
      - dist/web/

test_api:
  stage: test
  script:
    - ./scripts/test-api.sh dist/api/

deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh
```

By default:

- `test_api` downloads artifacts from both `build_api` and `build_web`, even though it only needs `dist/api/`.
- `deploy` downloads artifacts from both build jobs as well as any jobs with artifacts in previous stages.
- If multiple archives contain files at the same relative path, extraction may overwrite files, with results depending on download order.

The default behavior is convenient for small pipelines, but causes unnecessary downloads when multiple jobs produce independent artifacts. An API test job does not need the entire frontend bundle; a lint job checking only source code may not need any build artifacts at all.

To reduce downloads, explicitly declare which artifact-producing jobs the current job actually needs.

## 4. Using dependencies to select artifacts from earlier stages

`dependencies` specifies which earlier-stage jobs the current job downloads artifacts from. It alters the artifact download scope without changing stage order: the job still waits for earlier stages to finish according to the stage-based pipeline mechanism.

Example:

```yaml
stages:
  - build
  - test
  - deploy

build_api:
  stage: build
  script:
    - ./scripts/build-api.sh
  artifacts:
    paths:
      - dist/api/

build_web:
  stage: build
  script:
    - ./scripts/build-web.sh
  artifacts:
    paths:
      - dist/web/

test_api:
  stage: test
  dependencies:
    - build_api
  script:
    - ./scripts/test-api.sh dist/api/

test_web:
  stage: test
  dependencies:
    - build_web
  script:
    - ./scripts/test-web.sh dist/web/

lint:
  stage: test
  dependencies: []
  script:
    - ./scripts/lint.sh

deploy:
  stage: deploy
  dependencies:
    - build_api
    - build_web
  script:
    - ./scripts/deploy.sh dist/
```

Result:

| Receiving job | Artifacts downloaded |
| --- | --- |
| `test_api` | Only from `build_api` |
| `test_web` | Only from `build_web` |
| `lint` | Downloads no artifacts |
| `deploy` | From `build_api` and `build_web` |

If `dependencies` is omitted, the job downloads artifacts from all jobs in earlier stages. If an empty list `dependencies: []` is declared, the job downloads no artifacts from any upstream job.

Points to remember:

- Jobs listed in `dependencies` must belong to stages earlier than the current job.
- `dependencies` only selects artifacts; it does not create a DAG relationship to start a job earlier.
- If an upstream job produces no artifacts or is an unexecuted manual job, the dependent job can still run without failing solely due to missing artifacts.
- If an artifact has expired or been deleted, a job needing that artifact may fail during download.
- To fetch artifacts from a job in the same stage, use `needs:artifacts`, not `dependencies`.

## 5. Using needs:artifacts to select artifacts and reduce wait times

`needs` declares the jobs that the current job depends on. GitLab can start the job as soon as its listed dependencies complete, even if other jobs in earlier stages are still running. This creates a DAG (directed acyclic graph) pipeline.

When a job uses `needs`, it no longer automatically downloads all artifacts from earlier stages. The job downloads artifacts only from the jobs listed in `needs`. For each dependency, use `artifacts: true` or `artifacts: false` to control downloading.

```yaml
stages:
  - build
  - test

build_api:
  stage: build
  script:
    - ./scripts/build-api.sh
  artifacts:
    paths:
      - dist/api/

build_web:
  stage: build
  script:
    - ./scripts/build-web.sh
  artifacts:
    paths:
      - dist/web/

test_api:
  stage: test
  needs:
    - job: build_api
      artifacts: true
  script:
    - ./scripts/test-api.sh dist/api/

integration_check:
  stage: test
  needs:
    - job: build_api
      artifacts: true
    - job: build_web
      artifacts: false
  script:
    - ./scripts/check-api-contract.sh dist/api/
```

In this example:

- `test_api` waits for `build_api` and downloads its artifacts.
- `integration_check` waits for both `build_api` and `build_web`, but only downloads artifacts from `build_api`.
- `artifacts: false` does not remove the execution-order dependency; it only prevents downloading the archive from that job.

If the `artifacts` attribute is omitted, it defaults to `true`. Therefore, when you only need to wait for a job to finish without needing its output files, explicitly set `artifacts: false` to avoid downloading unnecessary data.

`needs` can fetch artifacts from jobs in the same stage, which `dependencies` does not support. However, do not combine `needs` and `dependencies` in the same job. Choose one mechanism based on how the pipeline should be orchestrated.

### When a dependent job might not exist

If a job listed in `needs` might be excluded from the pipeline by `rules`, the pipeline may fail to be created due to a missing dependency. Use `optional: true` when the job is genuinely optional:

```yaml
test_optional_component:
  stage: test
  needs:
    - job: build_optional_component
      optional: true
      artifacts: true
  script:
    - ./scripts/test-if-present.sh
```

Only use `optional: true` when the script can handle the absence of the artifact. If the artifact is a mandatory input, ensure the artifact-producing job is always present and succeeds.

## 6. Choosing between dependencies and needs:artifacts

Both keywords control which artifacts are downloaded, but they differ in orchestration behavior.

| Criterion | `dependencies` | `needs:artifacts` |
| --- | --- | --- |
| Select artifact-producing jobs | Yes | Yes |
| Disable all artifact downloads | `dependencies: []` | Use a `needs` list with `artifacts: false` for each job; or omit dependencies if appropriate |
| Fetch artifacts from same-stage jobs | No | Yes |
| Change wait ordering across stages | No | Yes; the job can start as soon as its dependencies finish |
| Wait on a job without downloading artifacts | No independent equivalent mechanism | Yes, using `artifacts: false` |
| Combine with the other keyword | Cannot combine with `needs` in the same job | Cannot combine with `dependencies` in the same job |

Choose `dependencies` when the pipeline still runs stage-by-stage and the main goal is reducing downloaded archives. Choose `needs:artifacts` when you want explicit dependency declarations, selective artifact downloads, and earlier DAG-based job execution.

For example, a lint job only needs checked-out source code, not build outputs. If it runs in standard stage order, `dependencies: []` is concise. If a job must also wait for another check job without needing its artifacts, `needs` with `artifacts: false` expresses that relationship clearly.

## 7. Avoiding duplicate downloads and file conflicts

Artifacts are extracted into the receiving job's working directory. If multiple jobs supply files with the same relative path, the files can overwrite one another.

For example, two build jobs both produce `dist/app.tar.gz`. If the deploy job downloads artifacts from both, the archive downloaded later may overwrite the file from the archive downloaded earlier. The result may be the wrong platform or version.

You can avoid this by:

- Having each job write outputs to a separate directory, such as `dist/linux/` and `dist/windows/`.
- Listing only required artifacts in `dependencies` or `needs`.
- Naming archives to distinguish job, platform, or commit.
- When consolidating outputs, using an explicit package job to receive and organize files.

Example:

```yaml
build_linux:
  stage: build
  script:
    - mkdir -p dist/linux
    - ./scripts/build.sh linux dist/linux/
  artifacts:
    name: "linux-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/linux/

build_windows:
  stage: build
  script:
    - mkdir -p dist/windows
    - ./scripts/build.sh windows dist/windows/
  artifacts:
    name: "windows-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/windows/

package_all:
  stage: package
  dependencies:
    - build_linux
    - build_windows
  script:
    - mkdir -p release
    - cp -R dist/linux release/linux
    - cp -R dist/windows release/windows
    - tar -czf release.tar.gz release/
  artifacts:
    paths:
      - release.tar.gz
```

The two build jobs store results in separate directories. The package job downloads only the two specified artifacts, then creates a consolidated package for the deploy job to use.

## 8. Artifacts and cache serve different roles

Artifacts and cache can both pass files across executions, but they have different goals.

| Criterion | Artifact | Cache |
| --- | --- | --- |
| Purpose | Save job outputs for other jobs or users to download | Reuse dependencies to reduce installation time |
| Examples | Binaries, `dist/` directory, test reports | `node_modules`, downloaded packages, dependency directories |
| Scope | Stored by GitLab tied to a job/pipeline | Stored by Runner and reusable across pipelines |
| Reliability | Deterministic output of a specific job and commit | Performance optimization data; may be lost or need regeneration |
| Download control | `dependencies`, `needs:artifacts` | `cache:key`, `cache:policy`, and cache configuration |

Do not use cache instead of artifacts when a downstream job needs the exact binary built in an earlier job. Cache can be shared or overwritten by key and is not an exact output handoff mechanism. Conversely, do not use artifacts to store package dependencies solely to speed up multiple pipelines; cache is better suited for that case.

## 9. Passing test reports and check results

Besides build files, jobs can generate reports for GitLab to display results in pipelines, merge requests, or the security dashboard. Use `artifacts:reports` to declare the report type.

JUnit example:

```yaml
unit_tests:
  stage: test
  script:
    - ./scripts/test.sh --junit reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
    expire_in: 1 week
```

`artifacts:reports` is uploaded regardless of whether the job succeeds or fails. `artifacts:paths` adds the ability to browse or download the report file in the archive. If you want to keep a copy of the file for inspection when tests fail, `when: always` applies to the regular artifact paths portion.

You can combine multiple report types if tools produce the exact formats supported by GitLab, such as JUnit, coverage, code quality, or security reports. Read the exact schema and format requirements for each type in GitLab documentation; simply setting a file extension does not make the content a valid report.

If a job needs to download another job's report artifact for further processing, explicitly specify the artifact archive and paths to pass. Do not assume every report is automatically extracted or exposed like a regular file without declaring `paths`.

## 10. Restricting artifact access

Artifacts may contain internal binaries, logs, configuration files, or test results. You should not assume everyone may download every artifact by default.

Use `artifacts:access` to restrict download permissions via the GitLab UI or API:

```yaml
package_internal:
  stage: package
  script:
    - ./scripts/package.sh
  artifacts:
    access: maintainer
    paths:
      - dist/
    expire_in: 1 week
```

Common values:

| Value | Who can download via UI/API |
| --- | --- |
| `all` | Based on project visibility and permissions; may include anonymous users in public pipelines |
| `developer` | Developer, Maintainer, and Owner |
| `maintainer` | Maintainer and Owner |
| `none` | Nobody can download via UI/API |

`artifacts:access` also applies to report artifacts. It does not prevent artifacts from being passed to downstream pipelines. Additionally, this setting does not automatically block job tokens from accessing artifacts via the Runner API; if you need to restrict job token access, configure the appropriate CI/CD feature visibility settings.

Do not put passwords, tokens, private keys, or files containing secrets into artifacts. If an output file contains sensitive information, minimize its contents, restrict access permissions, and set a short retention duration.

## 11. Controlling retention duration and download size

Large artifacts increase upload/download times, storage consumption, and Runner wait times. Practical measures include:

- Save only the required output directories, not the entire workspace.
- Use `artifacts:exclude` to omit debug files, source maps, or intermediate files not needed for handoff.
- Choose `expire_in` aligned with how long the pipeline needs the artifact.
- Use `dependencies: []` for jobs that do not need artifacts.
- Use `dependencies` or `needs:artifacts` to limit download sources.
- Split artifacts by platform or component if archives exceed size limits.
- Use a package registry or container registry for versioned release packages that must outlive the pipeline.

GitLab enforces artifact size limits according to instance, group, or project settings. On GitLab.com, current default archive limits may differ from Self-Managed; on Self-Managed, administrators can adjust them. Check your instance's actual limits rather than assuming any archive can be uploaded.

Do not use job artifacts as a long-term release repository. Artifacts are tied to pipelines and can expire; a URL fetching the latest artifact on a branch can point to a different file after the next pipeline. For versioned release binaries, use a package registry or container registry.

## 12. Complete example: building multiple components and downloading only needed outputs

Suppose an application has an API and a frontend. The pipeline needs to:

- Build the two components independently.
- Have API tests receive only API artifacts.
- Have frontend tests receive only frontend artifacts.
- Have lint download no artifacts.
- Have package receive both outputs.
- Have deploy receive only the packaged archive.

```yaml
stages:
  - build
  - test
  - package
  - deploy

build_api:
  stage: build
  script:
    - mkdir -p dist/api
    - ./scripts/build-api.sh dist/api/
  artifacts:
    name: "api-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/api/
    expire_in: 1 week

build_web:
  stage: build
  script:
    - mkdir -p dist/web
    - ./scripts/build-web.sh dist/web/
  artifacts:
    name: "web-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/web/
    expire_in: 1 week

test_api:
  stage: test
  dependencies:
    - build_api
  script:
    - ./scripts/test-api.sh dist/api/

test_web:
  stage: test
  dependencies:
    - build_web
  script:
    - ./scripts/test-web.sh dist/web/

lint:
  stage: test
  dependencies: []
  script:
    - ./scripts/lint.sh

package_release:
  stage: package
  dependencies:
    - build_api
    - build_web
  script:
    - mkdir -p release
    - cp -R dist/api release/api
    - cp -R dist/web release/web
    - tar -czf release.tar.gz release/
  artifacts:
    name: "release-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    paths:
      - release.tar.gz
    expire_in: 30 days
    access: developer

deploy:
  stage: deploy
  dependencies:
    - package_release
  script:
    - ./scripts/deploy.sh release.tar.gz
```

Artifact flow:

```mermaid
flowchart TD
  A["build_api"] -->|"dist/api/"| B["test_api"]
  A -->|"dist/api/"| P["package_release"]
  C["build_web"] -->|"dist/web/"| D["test_web"]
  C -->|"dist/web/"| P
  P -->|"release.tar.gz"| E["deploy"]
  L["lint"] -->|"No artifacts downloaded"| T["Checks complete"]
```

The test jobs download only their respective component's artifacts. The lint job downloads no artifacts. The package job receives both outputs to build a single release archive; the deploy job receives only that archive instead of re-downloading all build and test files from earlier stages.

If you want API tests to start as soon as the API build completes, without waiting for the frontend build, you can switch that job to `needs`:

```yaml
test_api:
  stage: test
  needs:
    - job: build_api
      artifacts: true
  script:
    - ./scripts/test-api.sh dist/api/
```

When using this approach, `test_api` runs according to DAG dependencies. Do not add `dependencies` to the same job.

## 13. Troubleshooting artifact transfer errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Job reports `No files to upload` | Wrong path or script did not create files | Check build logs, working directory, and file contents before the job ends. |
| Later job cannot find files from earlier job | Producing job did not declare `paths`, receiving job did not download the right dependency, or artifacts expired | Check `artifacts:paths`, `dependencies`, `needs:artifacts`, and `expire_in`. |
| Job downloads many unnecessary archives | `dependencies` or `needs` is not declared | Select the required source list or use `dependencies: []`. |
| Job fails while downloading required artifacts | Artifacts were deleted/expired, dependency does not exist, or access permissions are insufficient | Check source job, expiration, pipeline rules, and access permissions. |
| Files overwritten after downloading multiple artifacts | Multiple archives contain the same relative paths | Separate output directories per job or download only one appropriate source. |
| Job with `needs` misses artifacts from previous stage | Job only downloads from dependencies listed in `needs` | Add the artifact-producing job to `needs` and set `artifacts: true`. |
| Job not needing artifacts still downloads large files | Using defaults or `needs` with `artifacts: true` | Use `dependencies: []` or `artifacts: false` for the corresponding dependency. |
| Artifacts do not expire as expected | Keep-latest artifact setting for the latest pipeline is enabled | Check Keep artifacts from most recent successful jobs at the project/instance level. |
| Report appears in UI but original file cannot be downloaded | Only `artifacts:reports` was declared without `artifacts:paths` | Add the report file path to `paths` if browsing or downloading the archive is needed. |

When investigating, start at the artifact-producing job: confirm the files exist, paths are relative to the project root, and logs report successful upload. Next check the receiving job: confirm matching dependencies and ref/stage, that artifacts have not expired, and that access permissions are not restricted.

## 14. Checklist before passing artifacts

- [ ] Producing job properly declares `artifacts:paths`.
- [ ] Only files and directories needed by downstream jobs or users are saved.
- [ ] Artifact paths are relative to the repository root directory.
- [ ] Archive names are chosen appropriately when multiple platforms or build variants exist.
- [ ] `expire_in` is chosen according to usage duration and keep-latest policies are checked.
- [ ] `dependencies` is used to select jobs in earlier stages.
- [ ] `dependencies: []` is used for jobs that do not need artifacts.
- [ ] `needs:artifacts` is used if DAG dependencies or same-stage artifacts are needed.
- [ ] `artifacts: false` is set for dependencies that only need completion ordering without files.
- [ ] `needs` and `dependencies` are not combined in the same job.
- [ ] Multiple artifacts do not extract into the same path and overwrite files.
- [ ] `artifacts:reports` is used for GitLab-supported report formats, with `paths` added if raw files must be downloaded.
- [ ] Download access and retention duration are restricted for sensitive artifacts.
- [ ] Cache is used for regenerable dependencies; artifacts are used for exact deliverable outputs.
- [ ] Package registries or container registries are used for versioned, long-lived releases.

## 15. References

- [Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/) — creating artifacts, paths, naming, expiration, access, downloading, and keeping latest artifacts.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — syntax for `artifacts`, `dependencies`, `needs:artifacts`, and related keywords.
- [Make jobs start earlier with needs](https://docs.gitlab.com/ci/yaml/needs/) — DAG dependencies and how jobs start immediately once dependencies finish.
- [CI/CD artifacts reports types](https://docs.gitlab.com/ci/yaml/artifacts_reports/) — JUnit, coverage, code quality, security, and supported report types.
- [Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/) — differences between cache and artifacts, and using cache for dependencies.
- [Troubleshooting job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts_troubleshooting/) — upload, download, expiration, and missing artifact errors.
