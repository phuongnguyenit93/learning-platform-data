# Configuring Rules for Push, Merge Request, and Tag Without Duplicate Pipelines

Pushing a commit to a branch that has an open merge request can cause GitLab to create two pipelines: a branch pipeline and a merge request pipeline. If both execute build, test, scan, and deploy jobs, the team wastes runner capacity, produces duplicate reports, and may execute certain operations twice. Conversely, if rules exclude the wrong pipeline, changes may go untested or fail to release.

Control happens at two levels:

- `workflow: rules` determines **whether a pipeline is created**.
- `rules` within each job determine **whether that job is included in the created pipeline**.

To prevent duplicates, design the workflow for push, merge request, and tag sources first, and then define job-level rules for build, test, package, and release.

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. This lesson belongs to the **Comprehensive Practice** chapter and uses a unified configuration so branch pipelines, merge request pipelines, and tag pipelines run for their intended purposes without creating two pipelines for a single push.

## 1. Why Can One Push Create Two Pipelines?

Suppose the `feature/payment` branch has an open merge request targeting `main`. When a developer pushes a new commit to that branch, GitLab can create:

1. **Branch pipeline:** triggered by the push event.
2. **Merge request pipeline:** triggered because the merge request's source branch was updated.

If job configurations have rules matching both pipeline types without restricting pipeline creation, both pipelines can run concurrently.

~~~text
Push commit to feature/payment
              |
              +------------------------------+
              |                              |
              v                              v
     Branch pipeline                Merge request pipeline
     CI_PIPELINE_SOURCE=push        CI_PIPELINE_SOURCE=merge_request_event
              |                              |
              v                              v
         build/test                       build/test
              |                              |
              +---------------+--------------+
                              |
                       Resources consumed
                       twice for one push
~~~

Consequences can include:

- Runners executing the same test suite twice.
- Duplicate image builds or artifact uploads.
- Dashboards double-counting pipelines and skewing success rates.
- Two preview deploy jobs updating the same environment concurrently.
- Increased runner queue wait times when many branches have open merge requests.
- Higher CI/CD costs without adding test coverage value.

The goal is not to eliminate branch pipelines or merge request pipelines entirely, but to select the appropriate pipeline type for each branch state.

## 2. Distinguishing Pipeline Types Using `CI_PIPELINE_SOURCE`

The `CI_PIPELINE_SOURCE` variable indicates which event created the pipeline. This is the most important variable when writing rules across multiple pipeline sources.

| Value | Meaning |
| --- | --- |
| `push` | Pipeline created by a Git push, including branch pushes and tag pushes |
| `merge_request_event` | Pipeline created or updated by a merge request event |
| `schedule` | Pipeline created by a schedule |
| `web` | User selected Run pipeline in the GitLab UI |
| `api` | Pipeline created via the Pipelines API |
| `trigger` | Pipeline created using a trigger token |
| `pipeline` | Multi-project downstream pipeline |
| `parent_pipeline` | Child pipeline created from a parent pipeline |
| `chat` | Pipeline created via GitLab ChatOps |
| `external` | Pipeline triggered by an external CI service |
| `webide` | Pipeline created from the Web IDE |
| `external_pull_request_event` | Pipeline for an external pull request from GitHub |
| `security_orchestration_policy` | Pipeline created by a security orchestration policy |
| `ondemand_dast_scan` | On-demand DAST scan pipeline |
| `ondemand_dast_validation` | On-demand DAST validation pipeline |

A common pitfall: `push` does not represent branches alone. Pipelines triggered by pushing a tag also have `CI_PIPELINE_SOURCE=push`. To distinguish the two cases, check `CI_COMMIT_BRANCH` or `CI_COMMIT_TAG` as well.

Key ref variables:

| Variable | When Populated | Used For |
| --- | --- | --- |
| `CI_COMMIT_BRANCH` | Branch pipelines; absent in tag pipelines | Identifying branches |
| `CI_COMMIT_TAG` | Tag pipelines | Identifying release tags |
| `CI_COMMIT_REF_NAME` | Branch or tag | Displaying the ref name |
| `CI_COMMIT_REF_PROTECTED` | Whether the current ref is protected | Release gating |
| `CI_OPEN_MERGE_REQUESTS` | Branch/MR pipelines when the branch has associated MRs | Detecting branches with open merge requests |
| `CI_DEFAULT_BRANCH` | Projects with a default branch | Identifying the default branch |
| `CI_PIPELINE_SOURCE` | All pipelines | Distinguishing pipeline creation sources |

`CI_OPEN_MERGE_REQUESTS` lists up to four open merge requests using the current branch as their source. When this variable is non-empty, the branch is linked to at least one merge request.

## 3. Distinguishing `workflow:rules` from Job `rules`

These two rule levels serve different purposes and are evaluated at different times.

| Configuration | Scope | Question Answered |
| --- | --- | --- |
| `workflow: rules` | Entire pipeline | Should GitLab create this pipeline? |
| `job.rules` | Single job | Should this job be added to the pipeline? |

`workflow: rules` is evaluated before GitLab creates any jobs. If the workflow rejects the pipeline, no jobs in the file are added, even if individual jobs have matching rules.

Job `rules` are evaluated after the pipeline is accepted. A job appears only when one of its rules matches.

Example:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

unit_tests:
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

This configuration creates only merge request pipelines and adds `unit_tests` to them. Branch pushes, tag pushes, schedules, and API pipelines are not created because no workflow rule matches them.

When you need multiple pipeline types, expand the workflow rather than adding a catch-all `when: always` rule to every job.

## 4. Pattern to Avoid Branch Pipelines Duplicating Merge Request Pipelines

Core pattern to prevent duplicate pipelines:

~~~yaml
workflow:
  rules:
    # Allow merge request pipelines.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # If the branch has an open MR, skip the branch pipeline created by push.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Allow pushes to branches without an open MR.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

    # Allow tag pushes.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'

    # Sources independent of branch pushes.
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - if: '$CI_PIPELINE_SOURCE == "api"'
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'

    # Do not create pipelines for any other sources.
    - when: never
~~~

The order of rules matters:

1. Allow merge request pipelines first.
2. Suppress branch pipelines triggered by push if the branch has an open merge request.
3. Allow normal branch pushes when no merge request exists.
4. Allow tag pushes.
5. Allow independent sources that the project actively uses.
6. Reject all remaining sources.

The deduplication rule is scoped to `CI_PIPELINE_SOURCE == "push"`. As a result, schedules, APIs, triggers, or downstream pipelines can still run on a branch that has an open merge request if the workflow permits them.

Do not omit the source condition if the project needs scheduled pipelines on branches with open merge requests. A rule checking only `CI_COMMIT_BRANCH && CI_OPEN_MERGE_REQUESTS` would block non-push pipelines on that branch as well.

This workflow acts as an allowlist: unlisted sources are rejected by the final `when: never` rule. If the project uses ChatOps, external pull requests, Web IDE, security orchestration, or on-demand DAST scans, add the corresponding rule before the final rule. Keep only the sources your project actually needs.

## 5. Expected Results Table After Applying the Workflow

With the configuration above, expected outcomes are:

| Action | Pipeline Source | Ref Variables | Outcome |
| --- | --- | --- | --- |
| Push branch without MR | `push` | `CI_COMMIT_BRANCH` set, `CI_OPEN_MERGE_REQUESTS` empty | Creates branch pipeline |
| Push branch with MR | `push` | Branch and `CI_OPEN_MERGE_REQUESTS` set | Skips branch pipeline |
| Create or update MR | `merge_request_event` | MR details populated | Creates MR pipeline |
| Push tag | `push` | `CI_COMMIT_TAG` set, `CI_COMMIT_BRANCH` empty | Creates tag pipeline |
| Schedule on branch | `schedule` | `CI_COMMIT_BRANCH` may be set | Creates scheduled pipeline |
| Run pipeline from UI | `web` | May be branch or tag | Creates pipeline |
| Create pipeline via API | `api` | Depends on selected ref | Creates pipeline |
| Trigger via token | `trigger` | Depends on selected ref | Creates pipeline |
| Child pipeline | `parent_pipeline` | Per child pipeline config | Creates child pipeline |

Decision flow:

~~~mermaid
flowchart TD
  A["Pipeline creation event"] --> B{"CI_PIPELINE_SOURCE"}
  B -->|"merge_request_event"| M["Allow MR pipeline"]
  B -->|"push + branch"| C{"CI_OPEN_MERGE_REQUESTS set?"}
  C -->|"Yes"| X["Skip branch pipeline"]
  C -->|"No"| P["Allow branch pipeline"]
  B -->|"push + tag"| T["Allow tag pipeline"]
  B -->|"schedule / web / api / trigger / downstream"| O["Allow per policy"]
  B -->|"Other sources"| N["Do not create pipeline"]
~~~

If you want to keep branch pipelines even when an MR exists, remove the branch-push suppression rule and accept two pipelines per push. There should be a clear reason for doing so—for example, when branch pipelines run special integration checks that MR pipelines do not.

## 6. Why You Should Not Use `when: always` as a Final Rule

The following configuration easily causes duplicate pipelines:

~~~yaml
test:
  script:
    - ./gradlew test
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: never
    - when: always
~~~

The final rule adds the job to every remaining pipeline. When a push occurs on a branch with an open MR, both the branch pipeline and the MR pipeline may include this job.

Similar rules across multiple jobs make both pipelines nearly identical.

A better approach is to explicitly list allowed pipeline types:

~~~yaml
test:
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && !$CI_OPEN_MERGE_REQUESTS'
~~~

Here, the job runs in MR pipelines or branch pushes without an open MR. There is no catch-all rule matching every other source.

If a job needs to run in every pipeline accepted by the workflow, a broad rule can be used, provided you understand that the job will run in every created pipeline. Such a rule does not by itself prevent duplicate pipelines.

## 7. Understanding Rule Evaluation Order and Conditions

GitLab evaluates the `rules` list from top to bottom. The first matching rule determines whether the job is added or excluded and applies attributes such as `when`, `allow_failure`, and `variables`.

Example:

~~~yaml
security_scan:
  script:
    - ./scripts/security-scan.sh
  rules:
    - if: '$CI_COMMIT_TAG'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: on_success
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: on_success
    - when: never
~~~

Meaning:

- Tag pipelines do not run the security scan.
- MR pipelines run the security scan.
- Pipelines on the default branch run the security scan.
- Remaining cases exclude the job.

Within a single rule, multiple conditions combine with AND logic. Separate rules in the list act as alternatives; GitLab stops at the first matching rule and applies its attributes. For example:

~~~yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    changes:
      - "src/**/*.java"
      - "build.gradle"
~~~

The rule matches only if the pipeline is an MR **and** files matching the change patterns were modified. Multiple rules in the same list act like OR options: matching any single rule decides the job at that rule.

You cannot use dotenv variables generated inside a script to control `rules`, because `rules` are evaluated before jobs run.

## 8. Separating Shared Jobs and Merge-Request-Only Jobs

Once the workflow governs pipeline types, job rules should reflect each job's role.

Example:

~~~yaml
lint:
  stage: validate
  script:
    - ./gradlew spotlessCheck
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

unit_tests:
  stage: test
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

integration_tests:
  stage: test
  script:
    - ./gradlew integrationTest
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "src/**"
          - "integration-test/**"
          - "build.gradle"
          - "settings.gradle"
~~~

The `lint` and `unit_tests` jobs appear in MR pipelines and workflow-allowed branch pipelines. `integration_tests` is added only when an MR modifies relevant paths.

If the project only wants tests on MRs and the default branch, tighten the rules:

~~~yaml
unit_tests:
  stage: test
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

There is no need to repeat every workflow rule inside each job. Workflow decides the pipeline types; job rules decide which work runs within those pipelines.

## 9. Configuring Tag Pipelines for Releases

Tags typically represent release versions. Tag pipelines should run packaging, artifact signing, release creation, or production deployment per policy.

Example:

~~~yaml
package_release:
  stage: package
  script:
    - ./gradlew clean build
    - ./scripts/package-release.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'

deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh production
  environment:
    name: production
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  allow_failure: false
~~~

Tag pipelines have `CI_COMMIT_TAG`; do not use `CI_COMMIT_BRANCH` to identify tags. If tags must follow a version pattern:

~~~yaml
release:
  script:
    - ./scripts/release.sh "$CI_COMMIT_TAG"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
~~~

Regex checks only the tag naming format. It does not ensure the tag is protected or that the tag creator is authorized to release. Combine it with protected tags, protected environments, and deploy permissions.

## 10. Combining Branch, MR, and Tag in a Complete Configuration

The following example illustrates a common policy:

- MR pipeline: lint, unit tests, security scan.
- Branch pipeline: lint and unit tests on branches without an MR; default branch also runs packaging.
- Tag pipeline: release packaging and awaits manual production deployment.
- Schedule: periodic integration tests.
- Other pipelines: created only when permitted by workflow.

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - if: '$CI_PIPELINE_SOURCE == "api"'
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
    - when: never

stages:
  - validate
  - test
  - package
  - deploy

lint:
  stage: validate
  script:
    - ./gradlew spotlessCheck
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

unit_tests:
  stage: test
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

security_scan:
  stage: test
  script:
    - ./scripts/security-scan.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

package_default_branch:
  stage: package
  script:
    - ./gradlew clean assemble
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

package_release:
  stage: package
  script:
    - ./gradlew clean build
    - ./scripts/package-release.sh "$CI_COMMIT_TAG"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'

nightly_integration:
  stage: test
  script:
    - ./gradlew integrationTest
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'

deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh production "$CI_COMMIT_TAG"
  environment:
    name: production
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  allow_failure: false
~~~

In this configuration, schedules are not blocked by the deduplication rule because that rule applies only to the `push` source. If a schedule is configured to run on a branch that has an open MR, the scheduled pipeline is still created and `nightly_integration` is included.

The production deploy job appears only on protected tags. If an organization requires production deployment through a separate approval flow, configure protected environments and deployment approvals on the project.

## 11. Caveats with `rules:changes` on Branches, Tags, and Schedules

`rules:changes` adds a job only when relevant files change. However, how GitLab computes diffs depends on the pipeline type.

| Pipeline Type | How Changes Are Evaluated |
| --- | --- |
| Merge request pipeline | Compares changes in the merge request |
| Push to branch with prior commits | Compares against the previous commit |
| Push of a new branch | May always match because there is no prior SHA to compare |
| Tag pipeline | May always match because there is no typical push diff |
| Scheduled pipeline | Always treated as having changes unless `compare_to` is used |
| API/web pipeline | Should not be assumed to share MR diff semantics |

Example:

~~~yaml
docs_check:
  stage: test
  script:
    - ./scripts/check-docs.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "docs/**/*"
        - "*.md"
~~~

For MRs, the job runs only when documentation files change. If adding a `changes` rule to a scheduled pipeline, remember schedules have no push diff; the `changes` condition may always evaluate to true.

When you need to compare a branch against a fixed ref, use `compare_to`:

~~~yaml
branch_delta_check:
  script:
    - ./scripts/check-delta.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - "src/**/*"
          - "build.gradle"
~~~

`compare_to` compares the branch against the specified ref. Ensure the ref exists and fits the project's branching model. Variable support inside `compare_to` was added in GitLab 17.2; if running on older GitLab versions, check compatibility.

## 12. Using `rules:exists` to Check Repository Structure

`rules:exists` adds a job when files or patterns exist in the repository within GitLab's evaluation context.

Example running a Helm validation job only when the repository contains a chart:

~~~yaml
validate_helm:
  stage: validate
  script:
    - helm lint deploy/chart
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      exists:
        - "deploy/chart/Chart.yaml"
~~~

You can combine `if`, `changes`, and `exists` in the same rule. All conditions must evaluate to true.

Do not use `exists` to check for files generated by an upstream job in the same pipeline. Rules are evaluated before jobs execute, so they cannot see artifacts created later.

## 13. Separating Release Jobs and Test Jobs

A useful design principle is that test jobs run on MRs, while release jobs run only on protected tags.

Example:

~~~yaml
test:
  stage: test
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

publish:
  stage: package
  script:
    - ./scripts/publish.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
~~~

Do not expose publish credentials to test jobs if tests do not need them. Use protected variables and protected environments to restrict release permissions.

Never rely solely on tag naming to grant deploy permissions. A tag named `v1.2.3` might not be protected. Check `CI_COMMIT_REF_PROTECTED` and configure permissions in GitLab.

## 14. Sharing Rules with `!reference`

If multiple jobs share the same policy, you can declare shared rules and reuse them with `!reference`.

~~~yaml
.default_branch_and_mr_rules:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

lint:
  stage: validate
  rules:
    - !reference [.default_branch_and_mr_rules, rules]
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  rules:
    - !reference [.default_branch_and_mr_rules, rules]
  script:
    - ./scripts/test.sh
~~~

This reuses job rules. It does not replace workflow deduplication. If the workflow allows both branch and MR pipelines for a single push, reusing rules can still cause the jobs to run in both pipelines.

Do not put `workflow` `rules` inside a hidden job expecting `!reference` to reuse them as job rules. `workflow` is a top-level keyword with its own structure.

## 15. Ensuring Merge Request Pipelines Are Actually Triggered

For GitLab to create merge request pipelines, the root `.gitlab-ci.yml` configuration must have job rules or workflow rules matching:

~~~yaml
if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

A rule appearing solely inside an included file is not sufficient to satisfy the MR pipeline trigger requirement. Declare the MR condition directly in the root `.gitlab-ci.yml`.

Example:

~~~yaml
include:
  - local: ".gitlab/ci/common-jobs.yml"

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
~~~

If the workflow lacks an MR rule, or a `when: never` rule matches first, MR pipelines will not be created even if an included file contains MR jobs.

For merged results pipelines and merge trains, GitLab also uses `CI_PIPELINE_SOURCE == "merge_request_event"`. The difference lies in which commit/ref is tested, not the source value.

## 16. Avoiding Mixing `only`/`except` with `rules`

`only` and `except` are legacy syntax. GitLab recommends using `rules` for new configurations.

Avoid mixing jobs using `only/except` with jobs using `rules` in the same pipeline because their default behaviors differ. Jobs without `rules` generally do not run in MR pipelines by default, whereas jobs with `rules` can run in MR pipelines.

Example that creates pipelines with different job sets:

~~~yaml
legacy_build:
  script:
    - ./gradlew assemble

mr_test:
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

Pushing to a branch with an open MR can create a branch pipeline containing `legacy_build` and an MR pipeline containing `mr_test`. Two pipelines are created because each job follows a different policy.

Migrate jobs to a single `rules` model and define pipeline creation policy under `workflow: rules`.

## 17. Distinguishing Branch Pipelines, Merged Results, and Merge Trains

These concepts all relate to MRs but test different contents:

| Type | What Is Tested | Pipeline Source |
| --- | --- | --- |
| Branch pipeline | Current commit on the branch | `push` |
| Merge request pipeline | Contents of the source branch; ignores target branch changes | `merge_request_event` |
| Merged results pipeline | Simulated result of merging source into target | `merge_request_event` |
| Merge train pipeline | Result when queuing commits in a merge train | `merge_request_event` |

If a team needs to test compatibility against the target branch, basic branch pipelines or MR pipelines may be insufficient. Use merged results pipelines or merge trains per project settings.

Even though they test different contents, these MR pipelines share the same `CI_PIPELINE_SOURCE`. Do not attempt to distinguish them solely by source; use the appropriate MR variables and pipeline metadata for your needs.

## 18. Testing Rules Before Production Rollout

At a minimum, test the following cases:

| Scenario | Expected Pipeline | Expected Jobs |
| --- | --- | --- |
| Push feature branch without MR | Branch pipeline | Lint, unit tests |
| Open MR from that branch | MR pipeline | Lint, unit tests, scan |
| Push new commit to branch with MR | MR pipeline only | No second branch pipeline |
| Push release tag | Tag pipeline | Package release |
| Push unprotected tag | Tag pipeline may be created | No production deploy |
| Schedule on branch with MR | Scheduled pipeline | Scheduled jobs |
| Run pipeline from UI | Web pipeline if allowed by workflow | Per job rules |
| API-created pipeline | API pipeline if allowed by workflow | Per job rules |
| Child pipeline | Parent pipeline source | Child jobs with matching rules |

In a test project, inspect `CI_PIPELINE_SOURCE`, `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, and `CI_OPEN_MERGE_REQUESTS` to understand actual evaluation conditions. Do not print tokens or secrets when debugging variables.

Use CI Lint to validate YAML syntax and structure. Then create test branches, MRs, and tags to verify real pipeline behavior. CI Lint does not replace testing actual trigger events.

## 19. Diagnosing Duplicate or Missing Pipelines

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Every push to a branch with an MR creates two pipelines | Workflow does not suppress branch pushes when an MR is open | Add a rule checking `CI_OPEN_MERGE_REQUESTS` scoped to `push` |
| No MR pipeline created | Missing MR rule in root `.gitlab-ci.yml` or workflow excludes MRs | Allow `merge_request_event` before exclusion rules |
| Tag pipeline does not run | Workflow checks only `CI_COMMIT_BRANCH` | Add a `CI_COMMIT_TAG` rule |
| Tag job does not run | Job checks only branch conditions | Add an explicit rule for tags |
| Schedule blocked when branch has an MR | Branch-blocking rule is not restricted to `CI_PIPELINE_SOURCE == "push"` | Add the source condition so only branch pushes are excluded |
| Job runs in every pipeline | Broad trailing `when: always` or `when: on_success` rule | Explicitly state allowed pipeline types |
| Job skipped even though files changed | `rules:changes` pattern mismatch or unexpected source | Check paths and pipeline diff semantics |
| Job always runs on schedules | `rules:changes` without `compare_to` | Use `compare_to` or separate source conditions |
| Legacy `only`/`except` job behaves differently | Mixing legacy syntax with `rules` | Standardize all jobs on `rules` |
| Production deploy appears on unprotected tags | Checking only `CI_COMMIT_TAG` | Add `CI_COMMIT_REF_PROTECTED == "true"` and protected environments |

### Systematic Troubleshooting Steps

1. Count how many pipelines are created for a single push.
2. Open each pipeline and inspect its source, ref, and SHA.
3. Check the value of `CI_OPEN_MERGE_REQUESTS` on the branch in question.
4. Identify the first matching rule in `workflow`.
5. If the pipeline is created but missing jobs, inspect job `rules`.
6. Check included files and the root configuration file.
7. Re-test branch, MR, tag, and schedule scenarios after making fixes.

Do not fix missing jobs by appending a trailing `when: always` rule to "force the job to run"; that can reintroduce duplicate pipelines.

## 20. Pre-Adoption Pipeline Policy Checklist

- [ ] Identified all pipeline sources the project needs to support.
- [ ] Distinguished branch pushes from tag pushes despite sharing the `push` source.
- [ ] Workflow allows MR pipelines.
- [ ] Branch-pipeline suppression rule applies only to branch pushes with open MRs.
- [ ] Branch pushes without an MR still create pipelines.
- [ ] Tag pushes still create tag pipelines.
- [ ] Scheduled, API, web, trigger, and downstream pipelines are intentionally allowed.
- [ ] No catch-all `when: always` causing both branch and MR pipelines to run.
- [ ] Job rules have explicit conditions and clear ordering.
- [ ] `only/except` is not mixed with `rules`.
- [ ] `rules:changes` accounts for new branches, tags, and schedules.
- [ ] MR rules are declared directly in the root `.gitlab-ci.yml`.
- [ ] Production deploys appear only on protected refs with proper approvals.
- [ ] CI Lint and branch/MR/tag scenarios have been verified.
- [ ] Dashboards do not unintentionally count one push as two pipelines.

## 21. References

- [GitLab workflow keyword](https://docs.gitlab.com/ci/yaml/workflow/) — controlling pipeline creation and examples for avoiding duplicate pipelines.
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — rule ordering, `CI_PIPELINE_SOURCE`, `rules:if`, `changes`, and `exists`.
- [Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_OPEN_MERGE_REQUESTS`, and pipeline sources.
- [Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/) — MR pipeline configuration requirements, merged results, and merge trains.
- [Troubleshooting jobs](https://docs.gitlab.com/ci/jobs/job_troubleshooting/) — diagnosing unexpected job/pipeline behavior from `rules` and `changes`.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — syntax for `workflow`, `rules`, `only/except`, and related keywords.
