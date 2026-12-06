# Artifacts are deliverables or saved outputs from a job

A job in GitLab CI/CD can produce many types of outputs: build directories, installer packages, image metadata, test reports, or code quality analysis files. When a job finishes, the runner's workspace may be cleaned up and the next job may run on a different runner. If you need to keep outputs or hand them off to a downstream job, declare an **artifact**.

This lesson belongs to the **Artifacts and Reports** chapter of module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. The module teaches how to design GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to manage artifacts, cache, secrets, merge requests, and release environments to automate the software delivery process safely. This lesson focuses on how to save job outputs and pass them to where they are needed.

## Objectives

After this lesson, you can:

- Explain what an artifact is and why job outputs need to be saved.
- Declare `artifacts:paths`, `name`, `expire_in`, and `when`.
- Choose which jobs receive artifacts using `needs` or `dependencies`.
- Distinguish artifacts from cache and temporary files in the workspace.
- Save test reports as artifacts and structured reports.
- Restrict access, retention duration, and contents of artifacts.

## 1. What is an artifact?

An artifact is a file or directory collected by GitLab Runner from a job's workspace and uploaded to GitLab for storage after the job finishes. Artifacts can be downloaded from the job/pipeline UI (if the user has permission), or downloaded by another job for further processing.

Common examples of artifacts:

- A `dist/` directory containing the built application.
- `.jar`, `.war`, `.zip` files, or installer packages.
- Release packages created from tested source code.
- JUnit, coverage, security, or code quality reports.
- Metadata files such as version, commit SHA, or release manifests.

Artifacts create a clear handoff boundary between jobs. The build job is responsible for creating the output; the test, package, or deploy jobs can receive the exact files needed without rebuilding from scratch.

## 2. Declaring artifacts with `artifacts:paths`

The `artifacts:paths` key lists the files or directories GitLab needs to collect after a job runs. Paths are relative to the project root directory (`$CI_PROJECT_DIR`). Create the files before the job finishes and list only the outputs that actually need to be saved.

Example of a Node.js job building an application into `dist/`:

```yaml
build_app:
  stage: build
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
    - test -d dist
  artifacts:
    paths:
      - dist/
```

After `build_app` completes successfully, GitLab collects the `dist/` directory and saves it as an artifact of the job. Authorized users can download the artifact for inspection, or a job in a later stage can download it.

You can specify individual files:

```yaml
artifacts:
  paths:
    - dist/app.tar.gz
    - reports/build-summary.json
```

Or specify entire directories:

```yaml
artifacts:
  paths:
    - dist/
    - reports/
```

The paths must exist in the job's workspace. If the script writes outputs elsewhere, move or copy the files into the project directory or configure the output path accordingly before upload. Do not assume GitLab can arbitrarily collect files outside the project directory.

### Using globs and excluding files

`paths` supports patterns to select multiple files. You can use `exclude` to exclude files you do not want included in the archive:

```yaml
package_app:
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    exclude:
      - dist/**/*.map
      - dist/debug/**
```

In this example, source maps and debug files are excluded from the artifact. Exclusion patterns must explicitly specify the subpaths to omit; if you want to exclude all contents inside a subdirectory, use an appropriate pattern such as `dist/debug/**/*`. Inspect the actual archive to confirm there are no unexpected files.

### Saving files untracked by Git

You can use `artifacts:untracked: true` to include files not tracked by Git in the artifact. This option can be useful when build tools generate new files and you do not want to list every path individually. However, untracked files may include temporary or sensitive files; inspect the contents and combine with `exclude` if used. Do not enable this option by default for workspaces that might contain secrets.

## 3. Artifact naming and retention duration

### Archive naming with `artifacts:name`

You can name the archive so it is easy to identify by job, branch, or commit:

```yaml
build_app:
  script:
    - npm run build
  artifacts:
    name: "app-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
```

`CI_COMMIT_REF_SLUG` produces a ref name more suitable for filenames compared to raw branch names that may contain `/`. The artifact name helps distinguish outputs across pipelines, but does not change access permissions or the saved contents.

### Expiration with `expire_in`

Artifacts consume storage space. Use `expire_in` to set an appropriate retention period:

```yaml
artifacts:
  paths:
    - dist/
  expire_in: 1 week
```

Common values include `30 minutes`, `2 days`, `1 week`, or `1 month`. If `expire_in` is not declared, GitLab uses the default expiration configured by the instance. Expired artifacts can be deleted by GitLab's cleanup mechanism; do not rely on short-lived artifacts as long-term storage for releases.

GitLab has a setting that keeps artifacts from the latest successful pipeline on each ref in many default configurations. This behavior can be changed at the project or instance level and may keep artifacts around longer than `expire_in`. Check the artifact retention policy of the GitLab instance where your project runs, especially if you need to control costs or data lifecycle.

Choose expiration times based on purpose:

| Artifact type | Suggested retention to consider | Reason |
| --- | --- | --- |
| Intermediate test output | Short, e.g., a few days | Primarily serves debugging and recent pipelines |
| Build package for merge requests | Based on review duration | No need to keep long after the MR is merged or closed |
| Official release package | Based on release and retention policy | May need to be retrieved for rollback or auditing |
| Coverage/test reports | Based on analysis cycle | Keep long enough to compare and investigate failures |

If long-term storage is needed, push releases to a package/container registry or a storage system designed for that purpose. Job artifacts are typically suited for pipeline handoffs and short- to medium-term retention.

## 4. Choosing when to upload artifacts

By default, regular artifacts are uploaded when the job succeeds (`when: on_success`). You can change this with `artifacts:when`:

| Value | Behavior |
| --- | --- |
| `on_success` | Upload artifacts when the job succeeds; this is the default |
| `on_failure` | Upload artifacts when the job fails |
| `always` | Attempt to upload artifacts regardless of whether the job succeeds or fails |

Example saving logs and reports when tests fail:

```yaml
unit_tests:
  stage: test
  script:
    - mkdir -p reports
    - ./scripts/run-tests.sh --junit reports/junit.xml
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 1 week
```

`when: always` is useful when investigating failures, though the runner still needs to reach and complete the upload step. A job that is canceled or times out before the final step may not produce artifacts. Do not use `always` as a way to save every file in the workspace; list only necessary paths and exclude sensitive data.

## 5. How are artifacts passed to other jobs?

Jobs in later stages can download artifacts from jobs in earlier stages by default. For example:

```yaml
stages:
  - build
  - test

build_app:
  stage: build
  script:
    - mkdir -p dist
    - echo "compiled application" > dist/app.txt
  artifacts:
    paths:
      - dist/

test_app:
  stage: test
  script:
    - test -f dist/app.txt
    - cat dist/app.txt
```

`test_app` can read `dist/app.txt` because jobs in later stages download artifacts from the `build` stage. This is a file handoff mechanism, not direct filesystem sharing between two runners. The receiving job can run on a different machine and GitLab downloads the saved files into that job's workspace.

### Limiting downloaded artifacts with `dependencies`

If an earlier stage has multiple jobs, a later job downloads artifacts from all jobs in earlier stages by default. Use `dependencies` to download artifacts only from specified jobs:

```yaml
stages:
  - build
  - test

build_frontend:
  stage: build
  script:
    - ./scripts/build-frontend.sh
  artifacts:
    paths:
      - frontend/dist/

build_backend:
  stage: build
  script:
    - ./scripts/build-backend.sh
  artifacts:
    paths:
      - backend/target/

test_frontend:
  stage: test
  dependencies:
    - build_frontend
  script:
    - ./scripts/test-frontend-output.sh frontend/dist/
```

`test_frontend` downloads artifacts only from `build_frontend`, not backend outputs. If you do not want to download artifacts from any previous job, declare `dependencies: []`. `dependencies` controls which artifacts are downloaded; it does not bypass stage ordering barriers.

### Using `needs` to receive artifacts in a DAG

When a job uses `needs`, GitLab downloads artifacts from the jobs listed in `needs` by default. You can enable or disable artifact downloads individually per dependency:

```yaml
package_release:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_tests
      artifacts: false
  script:
    - tar -czf release.tar.gz dist/
  artifacts:
    paths:
      - release.tar.gz
```

The `package_release` job receives files from `build_app`, while also waiting for `unit_tests` to finish without downloading artifacts from the test job. With `needs`, a job can start as soon as the listed prerequisites finish, without waiting for all jobs in the previous stage.

When using `needs`, explicitly declare every job the current job must wait for and which artifacts it needs to receive. Do not combine `needs` and `dependencies` in the same job; use `needs:artifacts` to control artifacts when designing a DAG.

## 6. Distinguishing artifacts from cache

Artifacts and cache both store files, but they serve different goals:

| Criterion | Artifact | Cache |
| --- | --- | --- |
| Purpose | Hand off or save job outputs | Reuse data to reduce execution time |
| Examples | `dist/`, `.jar` packages, test reports | npm cache directory, downloaded dependencies |
| Relationship between jobs | Can download artifacts from specified jobs | Jobs using the same cache key can share cached data based on configuration |
| Lifecycle | Has `expire_in` and artifact retention policies | Reused or replaced according to cache key/policy |
| Correctness | Usually outputs that must match the exact pipeline/commit | Cache may be missing or stale; the job must be able to recreate it on a cache miss |

Selection rules:

- If the file is a build output that needs to be passed to test/deploy or downloaded, use an artifact.
- If the file consists of dependencies that can be re-downloaded and is only meant to speed up execution, use cache.
- Do not use cache to store official release packages.
- Do not assume the cache is always present or contains the latest contents.

Example using cache for dependencies while using artifacts for build outputs:

```yaml
build_app:
  image: node:22-alpine
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

`.npm/` is reusable data to speed up installation; `dist/` is the output that needs to be handed off. If the cache is absent, `npm ci` must still be able to install all dependencies completely.

## 7. Saving structured reports

In addition to regular file archives via `artifacts:paths`, GitLab supports `artifacts:reports` to recognize report formats such as JUnit, coverage, or security reports. GitLab can display report data in the merge request, pipeline UI, or corresponding sections.

Example declaring a JUnit report:

```yaml
unit_tests:
  stage: test
  script:
    - mkdir -p reports
    - ./scripts/run-tests.sh --junit reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
    expire_in: 1 week
```

`reports:junit` lets GitLab parse test results to display test cases, test failures, and related details. `paths` additionally saves the report file in the artifact archive so authorized users can download it. Report artifacts are handled separately and GitLab attempts to collect reports even when a job fails; `artifacts:when` primarily controls regular artifacts in `paths`.

Other report types must match the formats supported by GitLab. You cannot simply rename a file extension and expect GitLab to parse it; the test/scan tool must generate contents according to the corresponding schema.

## 8. Artifact access permissions

Artifacts may contain built code, internal reports, or sensitive data. Consider who can download artifacts from the UI or API and which jobs need to receive artifacts in the pipeline.

You can restrict artifact download access using `artifacts:access`:

```yaml
package_release:
  script:
    - ./scripts/package.sh
  artifacts:
    access: maintainer
    paths:
      - release/
    expire_in: 2 weeks
```

The `access` value restricts which user groups can download artifacts via the UI/API, depending on the options GitLab supports such as `all`, `developer`, `maintainer`, or `none`. Choose the lowest level that satisfies operational needs. Artifact access between jobs in a pipeline must be evaluated separately via `needs` or `dependencies`; do not use `access` as a substitute for minimal data-flow design.

Important notes:

- Do not include `.env`, private keys, cloud credentials, or configuration files containing tokens in `artifacts:paths`.
- Do not output secrets in JUnit, coverage, or security reports.
- Set an appropriate `expire_in` and delete artifacts no longer needed according to retention policies.
- Review project members' permissions to view/download artifacts and pipeline/job access permissions.
- Do not treat private artifacts as a secret store; downstream jobs can receive the files if the pipeline allows it.

## 9. Handing off release packages across build, test, and deploy

The comprehensive example below builds the application, verifies the output, packages it, and deploys it. The scripts are assumed to exist in the repository:

```yaml
stages:
  - build
  - test
  - package
  - deploy

build_app:
  stage: build
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
    - test -d dist
  artifacts:
    name: "build-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week

test_build:
  stage: test
  image: node:22-alpine
  needs:
    - job: build_app
      artifacts: true
  script:
    - test -f dist/index.html
    - ./scripts/smoke-test-build.sh dist/

package_release:
  stage: package
  image: alpine:3.21
  needs:
    - job: build_app
      artifacts: true
    - job: test_build
      artifacts: false
  script:
    - tar -czf release.tar.gz dist/
  artifacts:
    name: "release-$CI_COMMIT_SHORT_SHA"
    paths:
      - release.tar.gz
    expire_in: 2 weeks

deploy_staging:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: package_release
      artifacts: true
  environment:
    name: staging
  script:
    - ./scripts/deploy-staging.sh release.tar.gz
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Data flow:

1. `build_app` creates `dist/` and uploads it as an artifact.
2. `test_build` downloads the artifact from `build_app`, validates the output, and runs smoke tests.
3. `package_release` receives `dist/` again from `build_app`, while also waiting for `test_build` to succeed; it does not need to download test artifacts.
4. `package_release` creates `release.tar.gz` and uploads the release package.
5. `deploy_staging` receives the package from `package_release` and deploys to staging.

Declaring `needs` clarifies which job supplies files and which job is only a completion prerequisite. If a prerequisite does not produce needed files, set `artifacts: false` to avoid downloading unnecessary data.

## 10. Common errors when using artifacts

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Artifacts are not created | Wrong path, files were not created, or job ended before creating files | Check logs, `pwd`, `ls`, and `artifacts:paths` |
| Downstream job does not see files | Job does not download artifacts from the producing job or dependency is misconfigured | Check stages, `needs`, `dependencies`, and the `artifacts` option |
| Artifact contains too many files | Entire workspace declared or glob is too broad | Narrow `paths`, add `exclude`, and inspect the archive |
| Artifact expires before deployment | `expire_in` is too short or pipeline was delayed | Increase retention according to pipeline lifecycle or move packages to a registry |
| Artifact not uploaded when job fails | Using default `on_success` | Use `when: always` or `on_failure` if needed for diagnostics |
| Artifact is too large or upload is slow | Archive includes unnecessary files or outputs are not compressed/optimized | Save only files needed for handoff; use a registry for large/long-term packages |
| Sensitive data exposure | Artifact contains `.env`, tokens, keys, or debug logs | Remove sensitive files, restrict access, and revoke secrets if exposed |
| Job using `needs` does not receive expected artifact | Producing job is not listed or `artifacts: false` is set | Add the dependency and enable `artifacts: true` for the right job |

When investigating, inspect the artifacts directly on the job page and check the upload/download sections of the log. Do not look only at whether the job succeeded; a job may succeed without declaring an artifact path, or the artifact may have expired before the downstream job ran.

## Completion checklist

- [ ] Can explain that an artifact is a saved output from a job for handoff or download.
- [ ] Correctly declare `artifacts:paths` with paths inside the project workspace.
- [ ] Know how to use `name`, `expire_in`, `when`, `exclude`, and `untracked` appropriately.
- [ ] Distinguish artifacts from cache.
- [ ] Know that artifacts are downloaded from previous stages by default and can be restricted using `dependencies`.
- [ ] Use `needs` to receive artifacts according to a DAG relationship.
- [ ] Know how to declare structured reports such as JUnit.
- [ ] Restrict download access and retention duration for artifacts.
- [ ] Do not include secrets or unnecessary files in artifacts.

By choosing the right outputs, retention duration, and artifact-receiving jobs, you can establish a clear handoff flow from build to test, package, and deploy while keeping pipelines easy to inspect and saving storage space.
