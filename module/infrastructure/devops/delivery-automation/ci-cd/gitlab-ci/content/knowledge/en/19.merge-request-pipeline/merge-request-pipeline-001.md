# Designing Checks Dedicated to Merge Requests

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. A merge request (MR) is the point where a team reviews changes before merging them into the target branch. Dedicated MR pipelines help verify changes in the right review context, surface results to reviewers, and catch defects before code is merged.

This lesson guides you through creating MR pipelines, selecting appropriate jobs using `workflow:rules` and `rules`, avoiding duplicate pipelines, checking changed files, and protecting secrets when handling code from forks. After this lesson, learners can:

- Distinguish MR pipelines from branch pipelines and merged results pipelines.
- Create pipelines that run exclusively or preferentially for merge request events.
- Use `CI_PIPELINE_SOURCE` and `CI_MERGE_REQUEST_*` variables to identify the MR context.
- Design `rules` for linting, unit tests, security scans, and checks based on changed files.
- Avoid creating both a branch pipeline and an MR pipeline for the same push.
- Synchronize job creation conditions with `needs` and downstream jobs.
- Protect runners, variables, and secrets when running checks on MRs from forks.
- Use pipeline results as a gating condition before merging.

## 1. What is a merge request pipeline?

When a source branch creates or updates a merge request, GitLab can create a pipeline with the event source `merge_request_event`. This pipeline is called a merge request pipeline. It runs using the CI/CD configuration of the source branch and verifies the source branch contents within the MR context.

MR pipelines are useful for checks that must run before merging:

- Linting and source code formatting.
- Unit tests and integration tests.
- Build, dependency, and code quality checks.
- Security or license analysis.
- Documentation, configuration, and migration checks.
- Creating a review app so reviewers can inspect the running application.

Not every pipeline that runs when an MR exists is an MR pipeline. A push to the source branch can trigger a branch pipeline; the MR event can trigger an additional MR pipeline if the configuration allows it. Therefore, you must identify the pipeline based on `CI_PIPELINE_SOURCE`, not solely on the branch name.

## 2. Distinguishing branch pipelines, MR pipelines, and merged results pipelines

| Pipeline type | When it runs | Content checked |
| --- | --- | --- |
| Branch pipeline | When a push occurs on a branch and the configuration allows it. | Commits on that branch. |
| Merge request pipeline | When an MR is created or updated and the configuration allows MR pipelines. | Source branch content of the MR; a regular pipeline does not automatically create a merge commit with the target branch. |
| Merged results pipeline | When the merged results feature is enabled and project conditions are met. | A temporary merged commit combining the source branch and the target branch. |
| Merge train pipeline | When an MR joins a configured merge train. | Merged results in queue order, accounting for preceding changes in the train. |

An important distinction is that a regular MR pipeline checks the source branch. If the target branch changes after the check, that result does not prove the source branch will merge cleanly and work properly with the latest target state. Merged results pipelines check the temporary merged result; merge trains extend this check according to the expected merge order.

Choose the pipeline type based on your requirements:

- Use an MR pipeline for fast feedback on the author's changes.
- Use a merged results pipeline when you need to verify that the source branch is compatible with the current target branch.
- Use a merge train when the team needs to verify MRs in the expected merge order, reducing the risk of one MR breaking the state after a preceding MR is merged.

Merged results and merge trains depend on GitLab configuration, tier, and project prerequisites. Do not assume they are enabled just because MR pipelines are running.

## 3. Enabling MR pipelines with workflow and rules

GitLab needs to recognize that the configuration supports MR events. You can declare `workflow:rules` at the pipeline level and `rules` at the job level:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stages:
  - verify
  - test

mr_lint:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - npm ci
    - npm run lint

mr_unit_test:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - npm ci
    - npm test
```

`workflow:rules` determines whether a pipeline is created. Each job's `rules` determines whether that job is included in the created pipeline. These two layers answer two different questions:

- If `workflow:rules` has no matching rule, GitLab does not create a pipeline.
- If a pipeline is created but no job matches `rules`, the pipeline may have no jobs to execute.
- When `workflow:rules` allows creating an MR pipeline, jobs without `rules` may be included in the pipeline by default. If only some jobs have MR-specific rules, do not assume jobs without `rules` will be selected as intended; explicitly declare conditions for branch, release, or deploy jobs.

An MR pipeline requires job configurations that match `merge_request_event`. Simply adding `rules` to a single job while letting `workflow:rules` exclude MR events will not create an MR pipeline. The example above only allows MR pipelines; if the project also needs branch pipelines, add rules for branches and corresponding jobs as shown in the duplicate-pipeline avoidance example later.

The condition identifying MRs must be declared directly in the root `.gitlab-ci.yml` file. A rule that only appears in a file loaded via `include` does not satisfy GitLab's condition for enabling MR pipelines; keep at least one matching `rules` or `workflow:rules` entry directly in the root file.

## 4. Using predefined variables to identify the MR context

GitLab provides predefined variables that help jobs understand the MR being checked:

| Variable | Meaning |
| --- | --- |
| `CI_PIPELINE_SOURCE` | Source that triggered the pipeline; for MR pipelines, this is `merge_request_event`. |
| `CI_MERGE_REQUEST_IID` | IID of the merge request within the project. |
| `CI_MERGE_REQUEST_ID` | Global ID of the merge request. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Name of the source branch. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Name of the target branch. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` | SHA of the target branch; only has a value in merged results pipelines and is empty in regular MR pipelines. |
| `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH` | Path of the source project. |
| `CI_MERGE_REQUEST_PROJECT_PATH` | Path of the project containing the merge request. |
| `CI_MERGE_REQUEST_LABELS` | List of labels on the MR, if any. |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Type of MR pipeline: `detached`, `merged_result`, or `merge_train`. |

Example of logging non-sensitive information to aid investigation:

```yaml
show_mr_context:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "MR IID: $CI_MERGE_REQUEST_IID"
    - echo "Source: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - echo "Source project: $CI_MERGE_REQUEST_SOURCE_PROJECT_PATH"
```

The `CI_MERGE_REQUEST_*` variables are only available in pipeline contexts related to merge requests per GitLab documentation. In particular, `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` and `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` are empty in regular MR pipelines; they only have values in merged results pipelines. Do not use them to determine the diff in detached MR pipelines. Do not use MR variables in branch pipelines without checking whether the values exist. If a job needs to run in both branch and MR contexts, handle the case where MR variables are undefined.

## 5. Avoiding duplicate branch pipelines and MR pipelines

A common configuration mistake is that a single push to a branch with an open MR creates both a branch pipeline and an MR pipeline. For example:

```yaml
job:
  script:
    - npm test
  rules:
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

The first rule matches a branch pipeline that has `CI_COMMIT_BRANCH`; the second rule also allows an MR pipeline. As a result, two pipelines can appear for the same change. This wastes runner capacity and causes confusion when the MR displays multiple pipeline statuses.

You can use `workflow:rules` to prioritize MR pipelines and block branch push pipelines when the branch already has an open MR:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
```

Meaning:

- MR pipelines are allowed to be created first.
- Branch pipelines from pushes are blocked if the branch currently has an open MR.
- Branch pipelines still run for branches without an MR.
- Pipelines from tag pushes are still allowed.

If the project needs scheduled, web, trigger, or API pipelines, add separate rules for those sources. Using the condition `CI_PIPELINE_SOURCE == "push"` prevents accidentally blocking scheduled or triggered pipelines just because the branch has an open MR.

`workflow:rules` are evaluated in order; the first matching rule decides the outcome. Placing an overly broad blocking rule at the top can eliminate pipelines that the team wants to keep.

## 6. Selecting MR jobs with rules

An MR pipeline typically has a dedicated set of jobs for fast feedback and change quality verification:

```yaml
stages:
  - validate
  - test
  - security

mr_validate:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/validate-config.sh

mr_unit_test:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/unit-test.sh

mr_dependency_scan:
  stage: security
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/dependency-scan.sh
```

For each job, GitLab evaluates `rules` from top to bottom. The first matching rule determines attributes such as `when`, `allow_failure`, and whether the job is included in the pipeline. If no rule matches, the job is not added to the pipeline.

Do not mix legacy `only/except` with `rules` in the same job configuration. `only/except` is the legacy mechanism; for new configurations, use `rules` to express conditions clearly and consistently.

## 7. Running checks only when relevant files change

`rules:changes` helps avoid running unnecessary jobs. In MR pipelines, GitLab compares changes against the MR's target branch to determine which files were modified.

Example of running documentation checks only when changes occur in `docs/`:

```yaml
docs_check:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - docs/**/*
        - README.md
  script:
    - ./ci/check-docs.sh
```

Within a single rule, both `if` and `changes` must be satisfied. Thus, the job only runs in an MR pipeline and when documentation files have changed.

Example of checking database migrations:

```yaml
migration_check:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - db/migrations/**/*
        - src/main/resources/db/**/*
  script:
    - ./ci/validate-migrations.sh
```

A few notes:

- In MR pipelines, `rules:changes` compares against the target branch; in push pipelines, it defaults to comparing against the previous commit.
- For pipelines without a push event, such as scheduled or manually triggered pipelines, `rules:changes` may always evaluate to true if `compare_to` is not specified.
- For a new branch with no previous commits, `changes` may match because GitLab lacks a normal baseline for comparison.
- Use `compare_to` when you need to compare against a specific ref, but ensure the ref exists and matches the check's intent.

Do not use `rules:changes` to skip a required check if indirectly changed files could still affect it. For instance, changing a shared build file can affect every module even if specific test files did not change.

## 8. Synchronizing rules with needs and downstream jobs

When an MR job uses `needs`, the jobs it depends on must also exist in the corresponding pipeline. If a consumer is created for an MR but the producer only runs in branch pipelines, GitLab may report a missing dependency and fail to create the pipeline.

Inconsistent example:

```yaml
build:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
  script:
    - ./ci/build.sh

mr_test:
  stage: test
  needs: [build]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/test.sh
```

`mr_test` is created in the MR pipeline, but `build` is not created in that pipeline. The required dependency does not exist.

Synchronize the conditions:

```yaml
build:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./ci/build.sh

mr_test:
  stage: test
  needs: [build]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/test.sh
```

Only use `needs:optional` when the producer can genuinely be absent while the consumer remains valid. Do not use optional to mask a required build, test, or security scan step.

If using `rules:changes` on a producer, review every consumer that depends on that producer. A build job created only when source files change may not exist in an MR that only modifies documentation; the consumer job needs compatible conditions or must be designed not to depend on that job.

## 9. Example MR pipeline for a Java project

For a Java project using Maven, an MR pipeline can run validation, unit tests, and dependency checks. This pipeline does not deploy to production:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stages:
  - validate
  - test
  - security

mr_validate:
  stage: validate
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./mvnw --batch-mode --no-transfer-progress validate

mr_unit_test:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./mvnw --batch-mode --no-transfer-progress test
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml

mr_dependency_scan:
  stage: security
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/dependency-scan.sh
```

This pipeline:

- Runs the MR pipeline when an MR event is created or updated.
- Only creates pipelines for merge request events in this example.
- Runs Maven validate and unit tests on the same toolchain.
- Submits JUnit XML so GitLab displays test results even when the test job fails.
- Contains no production deploy jobs in the MR check flow.

The scripts and dependency scan are repository examples; ensure the wrapper has execute permissions, the scan plugin is configured, and the report path matches the actual output.

## 10. Review apps for merge requests

A review app is a temporary environment that lets reviewers open the application for an MR. A deploy job creates an environment based on the MR IID or branch slug; GitLab displays the URL in the merge request if the environment is configured properly.

Example:

```yaml
deploy_review:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://review-$CI_MERGE_REQUEST_IID.example.test
    on_stop: stop_review
    auto_stop_in: 3 days

stop_review:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: manual
      allow_failure: true
  script:
    - ./ci/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop
```

This is a conceptual example; infrastructure must be configured so each MR gets its own namespace or resources, and the stop job trigger condition must be verified when the MR closes. `auto_stop_in` helps set an automatic stop timer for the environment according to GitLab capabilities and project settings.

Review apps should not share production databases or credentials. Create isolated test data, restrict access permissions, and delete resources when the MR concludes to avoid accumulating unused environments.

## 11. Security when running pipelines from forks

MRs from forks require special caution. Code in a fork may be controlled by people outside the organization. Scripts in `.gitlab-ci.yml`, build plugins, or test code can read environment variables and access resources granted to the runner.

Principles:

- Do not grant production tokens, cloud keys, deploy keys, or shared secrets to jobs running untrusted code.
- Use isolated runners without access to internal networks or sensitive data unless necessary.
- Restrict job permissions and disable privileged mode if there is no genuine requirement.
- Do not run a fork pipeline in the parent project context with high-privilege secrets before reviewing the source code and the triggering user's permissions.
- Protect branches, environments, and sensitive variables with appropriate policies; do not assume protected variables are always provided to every MR.
- Grant only the review app permissions and test data required.
- Inspect artifacts, logs, and reports to avoid writing sensitive data to locations reviewers can download.

GitLab has settings allowing MR pipelines to access protected variables or protected runners under certain conditions, depending on the GitLab version and project configuration. Review branch protection policies, source/target branches, and settings allowing MR pipelines to use protected resources before enabling them. The safe default is to treat code from forks as untrusted and not provide production secrets.

Under current protection mechanisms, an MR pipeline can only access protected variables and protected runners when both the source branch and target branch are protected, the triggering user has push or merge permissions on the target branch, and both branches belong to the same project. MRs from forks do not satisfy the same-project condition. However, note another risk: by default, pipelines running in a fork cannot access the parent project's CI/CD variables, but if someone with permission runs a fork MR pipeline in the parent project, that pipeline can receive all of the parent project's variables. Because the fork's scripts and CI configuration can be controlled by the fork author, only perform this action after reviewing the source code and accepting the access permissions the job will have.

## 12. Requiring a successful pipeline before merge

Simply creating an MR pipeline does not mean GitLab will block merging when the pipeline fails. The project must enable appropriate merge control conditions, such as requiring pipelines to succeed before merging and configuring approvals according to team policy.

When designing gates:

- Identify which jobs are mandatory and which only provide informational feedback.
- Avoid setting `allow_failure: true` on mandatory check jobs if a failure must block the merge.
- Verify whether manual jobs are blocking the pipeline or treated as optional.
- Ensure MR pipelines are actually created for every type of MR the project accepts.
- Check the status of the latest pipeline attached to the MR before merging.
- Combine approvals and code owner reviews for sensitive changes.

If using merged results pipelines or merge trains, configure the corresponding gates so check statuses match the pipeline type the team wants to require.

## 13. Common errors and troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| MR does not create a pipeline | `workflow:rules` does not allow `merge_request_event` or no job matches. | Check both workflow-level and job-level rules. |
| A single push creates two pipelines | Both branch pipelines and MR pipelines are allowed. | Use workflow rules to block branch pushes when an MR is open. |
| MR job is not included in the pipeline | No rule matches or `changes` does not match the files. | Check `CI_PIPELINE_SOURCE`, rule order, and changes paths. |
| Pipeline reports missing `needs` job | Consumer is created, but producer is excluded by rules. | Synchronize rules or use `needs:optional` when appropriate. |
| MR pipeline does not test the merge result with target | Using a regular detached MR pipeline. | Enable merged results pipelines if the project needs merge result verification. |
| Job lacks MR variables | Job is running in a branch/schedule/child pipeline or variables are unavailable in that context. | Check `CI_PIPELINE_SOURCE` and variable usage conditions. |
| MR from fork does not run or stays pending | Runner is not allowed to pick up the job, tags do not match, or fork policy blocks it. | Check runner scope, tags, and project security settings. |
| MR pipeline reads unexpected secrets | Job runs in a context with access to variables or privileged runners. | Revoke/rotate secrets if needed, restrict permissions, and isolate runners. |
| Review app remains after MR closes | Stop job or auto-stop is not configured properly. | Check `on_stop`, environment name, and TTL. |

## 14. Process for designing and verifying MR pipelines

When adding an MR pipeline to a repository, follow this order:

1. **Identify supported events.** For example, MR events, branch pushes, tags, schedules, or web pipelines.
2. **Design `workflow:rules`.** Decide which pipelines are created and eliminate duplicate branch/MR pipelines if unnecessary.
3. **Categorize jobs.** Identify MR-only jobs, jobs shared with branches, and release-only jobs.
4. **Write targeted `rules`.** Use `if`, `changes`, or other conditions; remember the first matching rule wins.
5. **Check dependencies.** Every job in `needs` must exist in the same pipeline unless the dependency is genuinely declared optional.
6. **Check MR data.** Use `CI_MERGE_REQUEST_*` variables and handle cases where variables are absent.
7. **Assess security.** Review runners, secrets, artifacts, forks, and deploy permissions.
8. **Verify merge gates.** Determine which pipeline must succeed before merging.
9. **Test scenarios.** Create an MR, push additional commits, open an MR from a fork, push to a branch without an MR, and push a tag.
10. **Inspect actual pipelines.** Confirm pipeline source, job list, duration, artifacts, and MR status.

## 15. MR pipeline design principles

- Use `CI_PIPELINE_SOURCE == "merge_request_event"` to identify MR pipelines.
- Distinguish branch pipelines, MR pipelines, and merged results pipelines.
- Use `workflow:rules` to control pipeline creation and avoid duplicate pipelines.
- Use job-level `rules` to select lint, test, scan, and review app steps.
- Use `rules:changes` for path-based checks, but do not skip indirect dependencies.
- Synchronize `rules` of producers and consumers connected via `needs`.
- Do not include production deploy jobs in regular MR pipelines.
- Treat MRs from forks as untrusted code; do not provide production secrets.
- Protect runners and review apps with least privilege, isolated data, and TTLs.
- Enable appropriate merge checks so pipeline results act as an effective gate.
- Test every pipeline source rather than testing only a single push.

MR pipelines provide automated feedback directly within the review process. When jobs are properly selected by event source, pipelines are not duplicated, dependencies are consistent, and runners/secrets are protected, teams can use check results as a clear basis before merging changes.

## References

- [GitLab Docs: Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)
- [GitLab Docs: `workflow`](https://docs.gitlab.com/ci/yaml/workflow/)
- [GitLab Docs: Job rules](https://docs.gitlab.com/ci/jobs/job_rules/)
- [GitLab Docs: Merged results pipelines](https://docs.gitlab.com/ci/pipelines/merged_results_pipelines/)
- [GitLab Docs: Review apps](https://docs.gitlab.com/ci/review_apps/)
- [GitLab Docs: Predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
