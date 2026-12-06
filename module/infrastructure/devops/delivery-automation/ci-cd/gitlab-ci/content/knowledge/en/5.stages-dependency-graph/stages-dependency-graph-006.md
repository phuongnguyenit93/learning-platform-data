# Depending on Jobs That May Not Be Created and the Need for `optional`

In GitLab CI/CD, a job may be added to a pipeline only when conditions such as pipeline type, branch, file changes, or passed variables are met. When another job declares `needs` pointing to that conditional job, the pipeline must handle the case where the referenced job does not appear.

By default, a dependency in `needs` is required. If the referenced job is not created in the pipeline, GitLab cannot satisfy the dependency graph and may refuse to create the pipeline. The `optional: true` attribute allows a specific dependency to be absent. When that job is present, the dependency relationship remains in effect; when the job is not created, GitLab skips that specific relationship.

## 1. Why Might a Job Not Appear in a Pipeline?

GitLab does not necessarily create every job declared in `.gitlab-ci.yml` for every run. Configuration conditions determine which jobs are included in a pipeline. Common reasons include:

- `rules` adds the job only when a conditional expression evaluates to true, such as running security checks only on merge requests.
- `rules:changes` adds the job only when monitored paths have changes.
- `rules:exists` adds the job only when specified files or paths exist.
- `only` and `except` in legacy configurations restrict branches or pipeline types permitted to create the job.
- Configuration loaded via conditional `include`, so the job definition may not exist in some pipelines.

For example, the `security-scan` job is created only for merge requests:

```yaml
security-scan:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run security scan"
```

When a pipeline is created from a merge request, the condition is true and `security-scan` is added to the pipeline. When a pipeline is created from a regular push, the condition is false and GitLab does not create the `security-scan` job in that pipeline. A job omitted from the pipeline differs from a job that was created and failed: the first case means there is no job to schedule or wait for.

## 2. Dependencies Are Required by Default

Consider the following configuration:

```yaml
stages:
  - build
  - test
  - report

build-app:
  stage: build
  script:
    - echo "Build application"

security-scan:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run security scan"

publish-report:
  stage: report
  needs:
    - build-app
    - security-scan
  script:
    - echo "Publish pipeline report"
```

`publish-report` declares required dependencies on both `build-app` and `security-scan`. In a merge request pipeline, both jobs are present so GitLab can construct the dependency graph. In a regular push pipeline, `security-scan` is not created, yet `publish-report` still references it. GitLab cannot find that required job and may report an error during pipeline creation.

This is a configuration error occurring at the pipeline creation stage, before a Runner executes any commands. Therefore, there may be no job logs to investigate; you need to inspect the pipeline creation error message and check which jobs are added by `rules`, `only`, or `except`.

## 3. Using `needs:optional` for Dependencies That May Be Absent

To allow `security-scan` to be absent in some pipelines, declare the dependency in object form and set `optional: true`:

```yaml
stages:
  - build
  - test
  - report

build-app:
  stage: build
  script:
    - echo "Build application"

security-scan:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run security scan"

publish-report:
  stage: report
  needs:
    - job: build-app
    - job: security-scan
      optional: true
      artifacts: false
  script:
    - echo "Publish pipeline report"
```

In this configuration:

- `build-app` is a required dependency. `publish-report` must always wait for the build job to finish.
- `security-scan` is an optional dependency. If the job is created, `publish-report` waits for it to finish according to the `needs` relationship.
- If `security-scan` is not created, GitLab ignores that dependency relationship and still creates the pipeline.
- `artifacts: false` indicates that `publish-report` only needs an ordering relationship with `security-scan`, without downloading that job's artifacts.

The `optional` attribute sits on each individual entry in the `needs` list. It applies to that specific declared dependency and does not make the job's entire `needs` list optional. Other dependencies remain required unless they have `optional: true`.

## 4. Behavior in Each Case

For the example above, GitLab's behavior can be summarized as follows:

| Case | Behavior of `publish-report` |
| --- | --- |
| Both `build-app` and `security-scan` are created | Waits for both dependencies to finish before running. |
| `build-app` is created, `security-scan` is not created | Waits for `build-app`; ignores the missing optional dependency. |
| `build-app` is not created | The pipeline still has a missing required dependency and may fail to be created. |
| `security-scan` is created but fails | `optional: true` does not ignore failures of an existing job; the dependent job still follows normal failure rules. |

The last point is crucial: `optional: true` handles only the absence of a job from the pipeline. It does not mean "it is fine if this job fails." If you want to allow a job that is present to fail without blocking the pipeline, that is the purpose of `allow_failure`, which is a different attribute from `needs:optional`.

## 5. Be Careful When All Optional Dependencies Are Absent

If a job has only optional dependencies and none of those jobs are created, the effective dependency list becomes empty. The job then behaves as if `needs: []` were declared: it can start as soon as the pipeline is created, without waiting for standard stage boundaries.

The following example may cause a surprise:

```yaml
stages:
  - build
  - report

optional-metadata:
  stage: build
  rules:
    - if: '$CI_COMMIT_BRANCH == "release"'
  script:
    - echo "Create release metadata"

publish-summary:
  stage: report
  needs:
    - job: optional-metadata
      optional: true
  script:
    - echo "Publish summary"
```

On the `release` branch, `publish-summary` waits for `optional-metadata`. On other branches, the metadata job is not created; because no effective dependencies remain, `publish-summary` can run immediately, even though it is assigned to the `report` stage.

If `publish-summary` must still wait for a foundational task, declare that task as a required dependency:

```yaml
publish-summary:
  stage: report
  needs:
    - job: build-app
    - job: optional-metadata
      optional: true
  script:
    - echo "Publish summary after build"
```

In this example, `build-app` serves as a required anchor ensuring the report job does not run before the build finishes. `optional-metadata` only adds a waiting condition when it actually appears.

## 6. Optional Dependencies and Artifacts

When a job uses `needs` to depend on another job, GitLab downloads artifacts from the listed job by default if artifacts are available. With an optional dependency, explicitly decide whether the consuming job needs files produced by the optional job.

If no files are needed, set `artifacts: false` for that dependency:

```yaml
publish-report:
  stage: report
  needs:
    - job: build-app
      artifacts: true
    - job: security-scan
      optional: true
      artifacts: false
  script:
    - ./scripts/publish-report.sh
```

If artifacts are needed when the optional job is present, you can keep `artifacts: true` (the default) and write the script to handle the case where the file does not exist:

```yaml
publish-report:
  stage: report
  needs:
    - job: build-app
      artifacts: true
    - job: security-scan
      optional: true
      artifacts: true
  script:
    - if [ -f security-report.json ]; then echo "Use security report"; else echo "No security report for this pipeline"; fi
    - ./scripts/publish-report.sh
```

The shell example above suits Runners using a Unix-style shell. If a Runner uses PowerShell or another environment, write the corresponding file-check command. What matters is that the script must not assume the optional dependency's artifact always exists.

When the consuming job strictly requires an artifact, do not simply mark the dependency as optional and proceed as if the file were always present. Instead, ensure the artifact-producing job is always added to the pipeline, align the consuming job's `rules` with the artifact-producing job, or provide a fallback job that produces a compatible output.

## 7. Choosing the Right Approach for Each Relationship

Not every dependency should be set to `optional: true`. Determine the role of the referenced job:

| Requirement | Appropriate Configuration |
| --- | --- |
| Consuming job always needs the output of the data-producing job | Keep the dependency required and ensure the producing job is always added whenever the consuming job is added. |
| Consuming job can proceed when an extra verification step is not created | Use `optional: true` on that specific dependency. |
| Consuming job only makes sense when the data-producing job appears | Use matching `rules` conditions for the consuming job, or reorganize the configuration so both jobs are added under the same condition. |
| Consuming job needs an artifact even when a conditional branch omits the original job | Create a fallback job or default artifact; do not let the script assume an optional file is always present. |
| Consuming job must wait for a foundational step and may also wait for an extra step | Keep the foundational step as a required dependency and mark the extra step as optional. |

`optional: true` should reflect a business decision: whether the pipeline can genuinely proceed without that task. Do not use it merely to silence pipeline creation errors if the consuming job still needs the missing job's results.

## 8. Checking Configuration and Troubleshooting Errors

When GitLab reports that a job needs another job that is absent from the pipeline, inspect in this order:

1. Identify which job the consuming job declares in `needs`.
2. Open the referenced job's configuration and inspect `rules`, `only`, `except`, or `include` sources.
3. Determine which conditions match the running pipeline type, branch, variables, and current file changes.
4. Decide whether the dependency is required or optional based on actual input needs.
5. If optional, add `optional: true` to that exact `needs` entry; if required, adjust job creation conditions so the consuming job does not exist when the input is missing.
6. Verify the consuming job's artifacts and script in both cases—when the dependency is present and when it is absent.
7. Use CI Lint and trigger representative pipeline types, such as push and merge request pipelines, to confirm the dependency graph is constructed properly.

CI Lint helps catch syntax and some configuration errors, but you must test actual pipeline variants to confirm each `rules` branch produces the right set of jobs. A passing push pipeline does not prove that a merge request pipeline or a release-branch pipeline also has a valid graph.

## 9. Hands-On Practice

Create a `build-app` job that is always added to the pipeline and a `security-scan` job added only when `CI_PIPELINE_SOURCE` is `merge_request_event`. Create `publish-report` in a later stage, with a required `needs` on `build-app` and an optional `needs` on `security-scan`. Run one push pipeline and one merge request pipeline to observe the difference in the job list and when `publish-report` starts.

Next, remove `optional: true` from the `security-scan` dependency, rerun the push pipeline, and observe the error when the referenced job does not appear. Restore `optional: true`, then try removing the required `build-app` dependency to inspect behavior when all optional dependencies are absent. Compare this with having `build-app` as a required dependency.

Finally, have `security-scan` generate a report file. Test configuring `artifacts: true` and `artifacts: false` on the optional dependency. Update the `publish-report` script to handle the case where the file does not exist, then document in which scenarios an optional dependency is safe and in which scenarios job creation conditions must be aligned or a fallback output provided.
