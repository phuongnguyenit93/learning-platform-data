# Handling expired, missing, or mismatched-build artifacts

This lesson belongs to module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. The module provides hands-on guidance for designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, cache, secrets, merge requests, and release environments to automate software delivery safely.

Artifacts store job outputs for users to download or other jobs to use, such as binaries, installer packages, build directories, and test reports. When an artifact expires, fails to upload, or a downstream job accidentally downloads an artifact from a different build, pipelines can fail or release the wrong version. Troubleshooting requires identifying the artifact-producing job, source pipeline/ref/commit, output paths, retention duration, and artifact download relationships between jobs.

After this lesson, learners can configure artifact expiration, distinguish expired artifacts from artifacts that were never created, diagnose upload/download errors, ensure downstream jobs receive outputs from the current build, and choose storage policies suited to the release lifecycle.

## 1. How are artifacts created and used?

When a job finishes, GitLab Runner collects paths declared in `artifacts:paths` and uploads them to GitLab. Artifacts are attached to the job that created them and belong to the corresponding pipeline. Other jobs can download those artifacts via default stage ordering, `dependencies`, or `needs`.

```mermaid
flowchart TD
    A[Build job runs script] --> B[Creates files in CI_PROJECT_DIR]
    B --> C[Runner collects artifacts:paths]
    C --> D{Files match paths?}
    D -- No --> E[Warning: no matching files]
    D -- Yes --> F[Upload artifact to GitLab]
    F --> G[GitLab stores per retention policy]
    G --> H[Downstream job downloads artifact]
    G --> I[User downloads artifact]
    G --> J[Artifact expires or is deleted]
```

Example of a build job creating a `dist/` directory:

```yaml
build-app:
  stage: build
  script:
    - npm ci
    - npm run build
    - test -d dist
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week
```

`paths` specifies what contents to upload; `name` sets an identifiable artifact package name; `expire_in` sets retention time starting from when the artifact is uploaded. Paths in `artifacts:paths` are relative to the project directory (`CI_PROJECT_DIR`), regardless of which current directory the script changed into with `cd`.

## 2. Expired artifacts and retention policies

### `expire_in`

`artifacts:expire_in` lets you set a custom retention period for a job's artifacts. For example:

```yaml
artifacts:
  paths:
    - dist/
  expire_in: 3 days
```

Common values include `30 minutes`, `2 hours`, `3 days`, `1 week`, or `1 month`. Choose retention according to purpose:

| Artifact type | Reference retention | Reason |
| --- | --- | --- |
| Temporary logs and test reports | A few days | Used for investigating failures close to execution time |
| Development branch build artifacts | A few days to one week | Serves short-term testing and review |
| Packages for acceptance testing | Duration of the testing cycle | Needs enough time for QA and stakeholders to verify |
| Official release packages | Per release and retention policy | May need long retention for redeployment or auditing |

If a job omits `expire_in`, GitLab applies the default expiration configured at the instance level. Default values may vary across GitLab instances. Administrators can also configure artifact size limits and storage policies.

### Keeping artifacts from the latest successful pipeline

GitLab has an option to keep artifacts from the latest successful pipeline on each ref. When enabled, artifacts belonging to the latest successful pipeline of a branch/tag may be retained regardless of `expire_in`. Once a newer successful pipeline completes on the same ref, artifacts from the previous successful pipeline can revert to their declared expiration period.

This is helpful when you want to keep the latest artifact available for download or deployment, though you must understand its impact on storage usage. If many branches stay open for a long time and each has a latest successful pipeline, GitLab may retain artifacts across many refs. Setting a short `expire_in` does not necessarily make the latest artifact disappear immediately.

The keep-latest artifact option is managed in the project's CI/CD settings or under your GitLab policy. Check actual settings before concluding an artifact has not expired because `expire_in` was ignored.

### Keeping artifacts manually

The GitLab UI may provide a **Keep** action for unexpired artifacts, or artifacts can be manually retained depending on permissions and GitLab version. This is useful when preserving an output for review or investigation. Do not rely on manual keeping as a long-term retention policy for every build; use a registry or an appropriate release storage system if long-term retention is needed.

### Can expired artifacts be recovered?

Once an artifact has been deleted under the retention policy, GitLab cannot re-download it from that job. If the output is needed, you must rebuild it from the exact commit/ref and configuration, or retrieve it from a registry/storage location if a copy was previously published. Re-running a pipeline on the current branch can produce a new output, but does not automatically guarantee it is identical to the old artifact if dependencies, images, or build environments have changed.

For binaries or release packages requiring reproducibility, store the commit SHA, version, checksum, build metadata, and dependency details alongside them. If long-term retention is needed, publish packages to a package registry or container registry rather than relying solely on short-lived artifacts.

## 3. Missing artifacts: checking from the producing job

Missing artifacts usually stem from the job not generating files, incorrect path declarations, or the Runner failing to upload. Start at the producer job — the job expected to create the artifact.

### Non-existent or mismatched paths

Common causes include:

- The script writes output into `build/`, while `artifacts:paths` declares `dist/`.
- The script runs in another directory and creates files outside `CI_PROJECT_DIR`.
- Case mismatch in filenames, especially on case-sensitive Linux filesystems.
- Files are created only when a condition or test succeeds, yet the job ends before that step.
- Using an absolute path in `artifacts:paths` instead of a path relative to the project directory.
- Files are created inside a separate container/service or directory outside the workspace collected by the Runner.

Add a check right before the job finishes:

```yaml
build-app:
  script:
    - npm ci
    - npm run build
    - echo "Project directory: $CI_PROJECT_DIR"
    - pwd
    - find "$CI_PROJECT_DIR/dist" -maxdepth 2 -type f
    - test -f "$CI_PROJECT_DIR/dist/app.js"
  artifacts:
    paths:
      - dist/
```

If `find` or `test` fails, fix the build step or paths before troubleshooting upload. Do not use `artifacts:paths` to point to files that the job does not create.

### `no matching files` warning

If Runner logs report no files matching `artifacts:paths`, treat it as a sign that paths or output contents are wrong. In some cases the Runner may still finish the job with success status even when an artifact upload warning appears; therefore, inspect upload logs and confirm the artifact actually exists on the job page, rather than checking only the `success` status.

Check sequentially:

1. Did the job reach the command that creates the output?
2. Is the output located under `CI_PROJECT_DIR`?
3. Do directory/file names match case?
4. Does the glob pattern match the actual structure?
5. Was `artifacts:paths` overridden by shared YAML configuration or `extends`?

### Job failed with no artifacts

By default, regular artifacts are only uploaded when a job succeeds (`when: on_success`). To save logs or reports when tests fail, use `when: always` or `when: on_failure` depending on your goal:

```yaml
test-app:
  script:
    - npm test -- --reporter junit
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
      - reports/debug-summary.txt
    expire_in: 3 days
```

`when: always` collects artifacts whether the job succeeds or fails, but does not guarantee uploads when a job times out or the runner stops abruptly before collection. Ensure reports are generated before the job ends. Do not store secrets or dump entire environments into debug reports.

## 4. Artifact upload fails despite existing files

If files exist in the workspace yet upload fails, inspect infrastructure and policy causes:

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Upload rejected due to size | File or total artifact exceeds configured limit | Check file sizes, project limits, and instance limits |
| Upload timeout or network error | Runner lacks stable connection to GitLab or object storage | Check Runner logs, proxy, DNS, TLS, and storage service |
| Permission or authentication error | Runner/job cannot upload under current configuration | Check Runner registration, token, and artifact storage config |
| Disk full before upload | Runner workspace or temp area ran out of space | Check host/node disk usage and clean up per policy |
| Artifact has zero size or missing files | Script produced empty output or files were deleted before upload | Check `after_script`, cleanup steps, and command order |

`after_script` runs before the Runner collects artifacts. If `after_script` deletes the output directory, artifacts can be missing even if `script` created the files successfully. Check both `script` and `after_script` when files vanish at the end of a job.

## 5. Artifacts from the wrong build

One of the most dangerous bugs occurs when a downstream job downloads an artifact, yet that artifact belongs to a different pipeline, branch, or commit than the designer intended. This bug may not fail the pipeline; it can result in testing or releasing the wrong binary.

### Using the right job in the same pipeline

In pipelines using standard `stages`, jobs can download artifacts from earlier stages. Sources can be restricted with `dependencies`. When using a DAG with `needs`, a job only downloads artifacts from jobs declared in `needs` with downloads enabled.

Example:

```yaml
stages:
  - build
  - test
  - deploy

build-app:
  stage: build
  script:
    - ./build.sh
  artifacts:
    paths:
      - dist/

test-app:
  stage: test
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./test.sh dist/

deploy-app:
  stage: deploy
  needs:
    - job: build-app
      artifacts: true
    - job: test-app
      artifacts: false
  script:
    - ./deploy.sh dist/
```

`test-app` and `deploy-app` receive artifacts from `build-app` within the same pipeline. The deploy job also waits for tests to finish without downloading test artifacts. This clarifies both dependencies and data sources.

If using `dependencies`, specify the exact producer job and ensure the producer is in an earlier stage. Do not combine `dependencies` and `needs` in the same job; in a DAG, use `needs:artifacts` to select artifacts.

### Do not confuse artifacts with cache

Artifacts are outputs tied to a job/pipeline, usable as inputs for subsequent jobs or downloads. Cache is a mechanism to reuse data for speed, such as downloaded dependencies. Cache can be shared by key, expire, or be replaced; it does not guarantee a job uses the exact binary built in the current pipeline.

Never fetch release binaries from cache. Download artifacts from the exact job or fetch published packages by specific version/digest.

### Fetching artifacts from another pipeline

When using `needs:project`, GitLab fetches artifacts from the latest successful job on the specified ref in another project or the same project per configuration. This mechanism does not necessarily wait for the currently running pipeline to finish; thus, if there is a newer pipeline or multiple pipelines on the same ref, the job may fetch artifacts from a different run than expected.

With parent-child pipelines, `needs:pipeline:job` allows a child job to fetch artifacts from a specific job in the pipeline hierarchy by pipeline ID. This is more suitable when binding data to the exact parent run. Choose the mechanism based on whether you need "the latest successful build of a ref" or "the output of this exact pipeline."

When fetching cross-pipeline artifacts, store metadata about the artifact source such as project, pipeline ID, job, ref, and commit SHA. Do not rely solely on a filename like `app.zip`, because multiple pipelines can create files with the same name.

## 6. Verifying that artifacts belong to the right commit

Naming artifacts with commit/ref info helps operators identify outputs:

```yaml
build-app:
  script:
    - ./build.sh
    - printf '%s\n' "$CI_COMMIT_SHA" > dist/BUILD_COMMIT.txt
  artifacts:
    name: "app-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week
```

The `BUILD_COMMIT.txt` file records the source commit inside the artifact. Downstream jobs can verify it before testing or deploying:

```yaml
deploy-app:
  needs:
    - job: build-app
      artifacts: true
  script:
    - test -f dist/BUILD_COMMIT.txt
    - test "$(cat dist/BUILD_COMMIT.txt)" = "$CI_COMMIT_SHA"
    - ./deploy.sh dist/
```

This example uses POSIX shell. If a job downloads artifacts from another pipeline, the receiving job's `CI_COMMIT_SHA` may differ from the artifact source; in that case, compare against the commit SHA explicitly passed from the source pipeline or verified metadata, rather than mechanically comparing with the receiving pipeline's SHA.

For release packages, generate a checksum:

```bash
sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
sha256sum -c dist/app.tar.gz.sha256
```

Checksums detect file modification or download corruption during transfer. They do not by themselves prove the release source is trustworthy if both file and checksum come from the same unverified source. For critical releases, sign artifacts or images using securely managed keys and verify signatures before deployment.

## 7. Reducing the risk of artifacts expiring before use

Artifacts can expire before downstream jobs start if wait times are long, pipelines are delayed, or manual jobs wait too long for approval. Calculate the interval from when the producer uploads until the consumer actually downloads the artifact.

For example, a manual deploy job may wait several days. If artifacts are kept for only one hour, operators may be unable to download the package when clicking Play. For release flows with approvals, choose retention longer than expected wait times or publish packages/images to a registry with dedicated retention policies.

```yaml
build-release:
  stage: build
  script:
    - ./build-release.sh
  artifacts:
    paths:
      - release/
    expire_in: 14 days

deploy-production:
  stage: deploy
  when: manual
  needs:
    - job: build-release
      artifacts: true
  environment:
    name: production
  script:
    - ./deploy.sh release/
```

The 14-day period is only an example. Align retention with approval times and organizational storage policies. If packages must survive longer, do not rely on temporary pipeline artifacts.

## 8. Workflow for diagnosing expired, missing, or wrong artifacts

Follow these steps in order:

1. **Identify the producer job.** Locate the job expected to create the files and confirm it reached the build step.
2. **Verify outputs in the workspace.** Check `pwd`, `CI_PROJECT_DIR`, files, and sizes before the job ends.
3. **Inspect the upload.** Read Runner logs to confirm artifacts were collected and uploaded; look for `no matching files` warnings, size errors, or storage errors.
4. **Check retention.** Inspect `expire_in`, upload timestamp, keep-latest successful pipeline settings, and manual Keep actions.
5. **Identify the consumer source.** Inspect `needs`, `dependencies`, `needs:project`, or `needs:pipeline:job` to see where the job downloads from.
6. **Cross-check pipeline/ref/commit.** Compare pipeline ID, job ID, ref, commit SHA, and metadata inside the artifact.
7. **Check capacity and permissions.** If upload/download fails, review size limits, object storage, access permissions, and Runner logs.
8. **Rebuild or re-release under control.** If an artifact has expired, rebuild from the exact commit or retrieve a published version; do not use an arbitrary artifact merely because it shares the same filename.

| Symptom | Possible cause | First action |
| --- | --- | --- |
| Downstream reports artifact download failure | Artifact expired, producer did not upload, or job lacks access permissions | Open producer job and check artifacts/retention |
| Logs show `no matching files` | Wrong `paths` or output was not generated | Check workspace and paths relative to `CI_PROJECT_DIR` |
| Artifact exists but is missing some files | Glob mismatch, files deleted by cleanup, or output created outside workspace | Check `paths`, `exclude`, `after_script`, and command order |
| Artifact downloads yet binary is wrong version | Consumer pulled from a different pipeline/ref or build lacked metadata | Cross-check pipeline/ref/commit and metadata inside package |
| Artifact disappears after a few days | `expire_in` or retention policy deleted it | Check expiration timestamp and rebuild from a known commit |
| Upload rejected | Exceeds size limit or storage/network failure | Check sizes, project/instance limits, and object storage |
| Manual job has no artifact left when run | Artifact expired while waiting for approval | Increase retention or publish package to a registry |

## 9. Designing sustainable artifact policies

- Upload only necessary paths; avoid collecting the entire workspace.
- Set `expire_in` according to how long consumers need them and retention policies.
- Use artifacts for job outputs; use cache for regenerable dependencies.
- Explicitly declare `needs`/`dependencies` so consumers pull from the right producer.
- Embed commit SHA, version, checksum, and source metadata into build packages.
- For cross-pipeline flows, bind sources explicitly by project, pipeline, job, and ref.
- Publish long-term release packages to package/container registries with appropriate retention and access permissions.
- Audit artifacts containing secrets, sensitive logs, and reports with credentials.
- Monitor artifact sizes and storage limits to avoid filling object storage.

Expired, missing, or mismatched-build artifacts can usually be resolved quickly by tracing the exact producer, paths, retention, and pipeline source. When outputs are tied to an explicit commit, passed through clear dependencies, and stored appropriately per lifecycle, pipelines reduce the risk of testing or releasing the wrong version.
