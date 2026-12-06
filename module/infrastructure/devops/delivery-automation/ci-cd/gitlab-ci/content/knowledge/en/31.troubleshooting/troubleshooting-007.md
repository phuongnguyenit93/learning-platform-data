# Artifact Not Downloaded Due to Wrong Path, Dependencies, or Expiration

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Artifacts pass outputs from one job to another or store them for download after the pipeline finishes. When an artifact does not appear in the receiving job, cannot be downloaded from the GitLab UI, or reports as expired, check where the artifact is produced, how the receiving job declares its dependencies, and the retention period.

## How Are Artifacts Created and Passed Between Jobs?

Artifacts are files that GitLab Runner collects from the job's workspace after running the script. A job declares `artifacts:paths` to specify which files or directories to save. These paths are relative to the project directory (`$CI_PROJECT_DIR`), typically the repository root during the job run.

For example, if the build command produces `dist/index.html`, then `artifacts:paths` must point to `dist/`. Declaring `build/` or `public/` while the tool actually writes output to `dist/` prevents the Runner from finding the files to save.

```yaml
build_app:
  stage: build
  script:
    - npm ci
    - npm run build
    - test -d dist
    - find dist -maxdepth 3 -type f -print
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 7 days
```

In this example, the job saves the entire `dist/` directory as an artifact named with the commit hash. `expire_in` sets a seven-day retention period. The post-build checks help catch cases where the output directory does not exist or does not contain the expected files. The example uses shell commands commonly available on Linux runners; if a runner uses a different OS, replace the check commands accordingly.

When a later-stage job needs the build output, GitLab downloads the producer job's artifacts into the receiving job's workspace. How source jobs are selected depends on `dependencies` or `needs` configuration.

## Checking Artifact Paths

Path errors usually show up directly in the artifact-producing job. In that job's log, look for the `Uploading artifacts` section. If you see warnings like `no matching files` or messages requiring paths relative to the working directory, the Runner could not find files matching `artifacts:paths`.

Follow these steps in order:

1. Determine the exact working directory and output directory of the build command. Inspect the build command's log to verify whether the build completed.
2. List files after building, such as `pwd`, `ls -lah`, and `find dist -maxdepth 3 -type f -print` on a Linux runner.
3. Compare actual paths against each entry in `artifacts:paths`. Paths must be relative to the project directory, not to whatever directory the pipeline author happened to have open locally.
4. Update `paths` to match the actual output, then rerun the pipeline and inspect the artifact upload log.

For example, if the build produces `dist/` yet YAML declares `build/`, fix it to:

```yaml
artifacts:
  paths:
    - dist/
```

If the build creates files in a subdirectory, declare the exact relative path, such as `packages/web/dist/`. Globs can be used to select multiple files, but verify the pattern matches the actual directory structure. Avoid absolute paths or paths tied to a developer workstation's repository location, because the Runner's workspace may be located elsewhere.

If the build job fails before producing complete output, artifacts may also fail to upload. By default, artifacts are uploaded only when the job succeeds. For diagnostic logs, you may consider `artifacts:when: always` to preserve logs even when the script fails; use this only when needed and verify that saved contents are safe.

## Checking Dependencies Between Producer and Consumer Jobs

A successfully saved artifact may still fail to appear in a downstream job if the receiving job does not download artifacts from the right source job.

In stage-based pipelines, `dependencies` specifies which previous-stage jobs the current job downloads artifacts from. Example:

```yaml
stages:
  - build
  - verify

build_app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

verify_artifact:
  stage: verify
  dependencies:
    - build_app
  script:
    - test -f dist/index.html
    - echo "Artifact is present in the verify job workspace"
```

Here, `verify_artifact` downloads artifacts from `build_app`. If configured with `dependencies: []`, the job downloads artifacts from no jobs. If the `dependencies` list omits `build_app` or misspells the job name, the `dist/` directory will not be transferred to the receiving job.

Pipelines using `needs` can download artifacts directly from jobs declared in the `needs` list. The `artifacts` attribute controls whether to download a given job's artifacts:

```yaml
verify_artifact:
  stage: verify
  needs:
    - job: build_app
      artifacts: true
  script:
    - test -f dist/index.html
```

With `needs`, the receiving job downloads artifacts only from jobs listed in `needs`; setting `artifacts: false` skips that job's artifacts. Therefore, when converting a pipeline to `needs`, review the list of source jobs and the `artifacts` setting for each item. Pick the configuration matching the pipeline flow and avoid mixing `needs` and `dependencies` in the same job.

When checking, compare the source job name in YAML against the job name on the pipeline. Then open the receiving job's log and look for the artifact download section. If the log has no download step from the expected source job, check `dependencies` or `needs`; if the download step ran yet files are still missing, inspect the path saved by the source job and where the files land in the receiving job's workspace.

## Checking Artifact Expiration

An artifact can be created properly and passed correctly between jobs, yet no longer be downloadable because it expired. The `expire_in` field specifies how long GitLab retains artifacts, for example:

```yaml
artifacts:
  paths:
    - dist/
  expire_in: 7 days
```

After this period, GitLab may delete the artifact and download links will stop working. If `expire_in` is omitted, the default retention is determined by project or instance GitLab settings. When longer retention is needed, choose a period suited to the team's testing, release lifecycle, and traceability needs.

GitLab has an option to keep artifacts from the latest successful pipeline jobs on a ref. When enabled, artifacts from the latest pipeline may remain kept even after `expire_in` elapses. Thus, when investigating old artifacts, check both the YAML expiration and the project's artifact retention settings; do not draw conclusions from `expire_in` alone.

If an artifact has expired and been deleted, normal recovery is to rerun the pipeline to produce a new artifact. If you need to download artifacts for an older release, confirm the artifact still exists before relying on its download link. For outputs requiring long-term storage, design a dedicated release or package storage flow rather than setting overly long CI artifact retention without clear purpose.

## Error Isolation Workflow

When users report an artifact cannot be downloaded, trace the lifecycle from the producer job to the consumer job or download UI:

| Symptom | Cause to check | How to fix |
|---|---|---|
| Producer job log reports `no matching files` | Wrong `artifacts:paths` or build command produced no output | Inspect workspace, build command, and fix relative paths |
| Producer job succeeds yet no artifact appears on job page | Missing artifact config, path mismatch, or upload failure | Inspect `Uploading artifacts` section, `paths`, and upload errors |
| Consumer job runs yet lacks required directory/files | `dependencies` or `needs` missing source job, wrong name, or artifact download disabled | Add source job and enable artifact download appropriately |
| Artifact appears on job page yet download link no longer works | Artifact expired or was deleted by retention policy | Check `expire_in` and artifact keep settings; rerun pipeline if a fresh build is needed |
| Consumer job downloads artifact yet file check still fails | Source job saved a different directory layout than what consumer job expects | Inspect artifact structure and adjust check command or paths |

A practical inspection pass should follow this order:

1. Open the pipeline for the exact commit and identify the artifact-producing job.
2. Check the build log to confirm output was generated; inspect `Uploading artifacts` to confirm the Runner found and uploaded the right files.
3. Open the receiving job configuration and verify `dependencies` or `needs` references the exact source job and allows artifact download.
4. Check the receiving job log to confirm GitLab downloaded the artifact; verify file paths and names in the workspace before the consuming step runs.
5. If downloading from the GitLab UI or API, confirm the artifact still exists and has not expired; cross-check the project's retention policy.
6. Rerun the pipeline after fixing the root cause and verify the receiving job uses the right files.

## Practice: Fixing a Pipeline That Cannot Find an Artifact

Suppose a pipeline has a `build_frontend` job that creates the `dist/` directory, and a `publish_preview` job that needs `dist/index.html`. The build job declares `artifacts:paths` as `build/`, while the publish job downloads artifacts only from `lint_frontend`. When run, the build job reports no files matching the artifact path and the publish job lacks `dist/index.html`.

Fix it in these steps:

1. Change `build_frontend`'s `artifacts:paths` to `dist/` to match the output.
2. If the pipeline uses `dependencies`, declare `build_frontend` in `publish_preview`'s list. If using `needs`, add `build_frontend` with `artifacts: true`.
3. Set `expire_in` appropriate to how long testing or downloading is needed.
4. Rerun the pipeline. Confirm the build job log shows artifacts uploaded and the publish job log shows artifacts from `build_frontend` downloaded.
5. Check `dist/index.html` in `publish_preview`'s workspace before running the publish step.

Complete example configuration using `needs`:

```yaml
stages:
  - build
  - publish

build_frontend:
  stage: build
  script:
    - npm ci
    - npm run build
    - test -f dist/index.html
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

publish_preview:
  stage: publish
  needs:
    - job: build_frontend
      artifacts: true
  script:
    - test -f dist/index.html
    - echo "Ready to publish preview"
```

In a real pipeline, replace `npm run build`, the `dist/` path, and the publish command with your project's tools, output directory, and workflow. Never put tokens, private keys, or secret files into artifacts that can be downloaded by users who should not have access.

## Checklist Before Concluding the Fix

- [ ] Producer job completes and creates the right files in the workspace.
- [ ] `artifacts:paths` matches relative paths from the project directory.
- [ ] The `Uploading artifacts` log confirms files were found and uploaded.
- [ ] Consumer job references the exact source job via `dependencies` or `needs`.
- [ ] Configuration allows downloading artifacts and consumer job log confirms download.
- [ ] Artifact has not expired and retention period fits usage needs.
- [ ] Pipeline reruns successfully and consumer job can read the required files.
