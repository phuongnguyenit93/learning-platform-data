# The `CI_PIPELINE_SOURCE` Variable and Using It in Conditions

GitLab can create pipelines from many events: pushing source code, creating a merge request, scheduled runs, manual UI actions, or API calls. Each pipeline creation source has a different purpose and context. The predefined variable `CI_PIPELINE_SOURCE` indicates which source initiated the current pipeline, allowing `.gitlab-ci.yml` configurations to select the right jobs for each situation.

In the GitLab CI/CD module, understanding pipeline sources helps organize testing, security checks, releases, and periodic tasks appropriately for each event. This lesson explains common values of the variable, how to use it in `rules` and `workflow:rules`, and how to avoid creating duplicate pipelines.

## 1. What is `CI_PIPELINE_SOURCE`?

`CI_PIPELINE_SOURCE` is a predefined variable provided by GitLab to pipelines. Its value is a string describing the event or mechanism that created the pipeline. For example:

- `push`: pipeline created by a push to a branch or tag.
- `merge_request_event`: pipeline created for a merge request event.
- `schedule`: pipeline created by a configured schedule.
- `web`: pipeline started from the **Build > Pipelines** page via the UI run pipeline action.
- `api`: pipeline created through the Pipelines API.
- `trigger`: pipeline triggered using a trigger token.

GitLab also supports other sources depending on features and versions, such as `parent_pipeline` for child pipelines, `pipeline` for multi-project pipelines, `chat` for ChatOps, `webide` for actions from the Web IDE, `external_pull_request_event` for external pull requests, and security-related sources. When using a less common value, check the documentation for your running GitLab version.

Common sources and how to identify them:

| `CI_PIPELINE_SOURCE` value | Pipeline creation event | Common use case |
| --- | --- | --- |
| `push` | Push to branch or tag | Verify source code after new commits. |
| `merge_request_event` | Merge request event | Run tests and review checks before merging. |
| `schedule` | Pipeline schedule | Periodic scans, data synchronization, or nightly checks. |
| `web` | User runs pipeline in GitLab UI | Run on-demand tasks or manual tests. |
| `api` | Pipelines API | Integrate pipelines with external systems. |
| `trigger` | Trigger token | Launch pipelines from webhooks or other automation systems. |
| `parent_pipeline` | Child pipeline | Run child pipeline configurations invoked by a parent pipeline. |
| `pipeline` | Multi-project pipeline | One project triggers a pipeline in another project. |
| `chat` | ChatOps | Start jobs via integrated chat commands. |
| `webide` | Action from Web IDE | Run pipelines tied to Web IDE workflows. |

`CI_PIPELINE_SOURCE` describes what created the pipeline, not the branch name, tag name, or job status. For example, a pipeline created by pushing a tag still has source `push`; to distinguish tags from branches, also check `CI_COMMIT_TAG` and `CI_COMMIT_BRANCH`.

## 2. Using the variable in `rules:if`

`rules` decides whether a job is added to a pipeline and can set attributes such as `when` or `allow_failure`. Each rule is evaluated in order from top to bottom; GitLab uses the first matching rule. If no rule matches, the job is not added to the pipeline when configured with `rules`.

Example running checks only for merge requests:

```yaml
review-check:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run merge request checks"
```

The `review-check` job is created only in pipelines with source `merge_request_event`. Normal push pipelines will not include this job. The expression in `if` is evaluated by GitLab at pipeline creation time; it is not a shell command executed inside the Runner.

You can combine the source with other predefined variables to narrow conditions:

```yaml
branch-build:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - echo "Build branch commit"

tag-release:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
  script:
    - echo "Prepare tag release"
```

Both jobs check that the source is `push`, then distinguish branches and tags using the corresponding variables. `CI_COMMIT_BRANCH` has a value in branch pipelines; `CI_COMMIT_TAG` has a value in tag pipelines. Do not rely on `CI_COMMIT_BRANCH` to identify tag pipelines.

A rule can combine multiple conditions using `&&` (AND) or `||` (OR). The following example runs integration tests in scheduled pipelines or web pipelines, but only when the `RUN_INTEGRATION` variable is set to `true`:

```yaml
integration-tests:
  stage: test
  rules:
    - if: '($CI_PIPELINE_SOURCE == "schedule" || $CI_PIPELINE_SOURCE == "web") && $RUN_INTEGRATION == "true"'
  script:
    - echo "Run integration tests"
```

Wrap YAML expressions in quotes to prevent special characters from altering how YAML parses the string. The compared variable value must match the actual value exactly; for example, `true`, `True`, and `1` are different strings.

## 3. Distinguishing `workflow:rules` and job `rules`

`workflow:rules` decides whether a pipeline is created. `rules` inside a job decides whether that job is added to a pipeline that has been allowed to be created. These two levels answer different questions:

- `workflow:rules`: Should a pipeline be created for the current event?
- Job `rules`: If the pipeline is created, should this job appear in the pipeline?

For example, the configuration below only allows pipeline creation for branch pushes, tag pushes, merge requests, and schedules:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

stages:
  - test

quick-check:
  stage: test
  script:
    - echo "Run basic checks"
```

The final `when: never` rule excludes unlisted sources. If you want to allow pipelines created from the API, UI, or trigger tokens, add the corresponding conditions before the final rule.

In practice, it is not always necessary to filter all sources at the workflow level. Use `workflow:rules` only when you want to control the set of pipelines permitted to exist; use job `rules` when you only want to vary the set of jobs per source.

## 4. Avoiding duplicate branch and merge request pipelines

When a branch has an open merge request, a single push can create both a branch pipeline and a merge request pipeline if the configuration allows both. This sometimes causes the same test suite to run twice, consuming Runner capacity and making results confusing to inspect.

A common approach is to prefer merge request pipelines and skip branch pipelines created by pushes once that branch has an open merge request:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
```

Rule order matters:

1. Merge request pipelines are allowed.
2. Branch push pipelines are excluded if the branch has an open merge request.
3. Branch push pipelines without open merge requests are allowed.
4. Tag push pipelines are allowed.
5. Other sources are excluded by the final rule.

If the project needs scheduled, API, or trigger pipelines, add the corresponding rules before `when: never`. The example above is one specific policy, not a mandatory configuration for every repository. A project may need to keep both branch pipelines and merge request pipelines for different verification purposes.

## 5. Example: selecting jobs by pipeline source

A repository can use the same `.gitlab-ci.yml` file for multiple workflows. The following example runs linting on pushes and merge requests, runs security checks in merge requests, runs periodic tasks on a schedule, and provides a manual packaging job from the UI:

```yaml
stages:
  - verify
  - package

lint:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run lint"

security-scan:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run security scan"

nightly-check:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - echo "Run scheduled checks"

manual-package:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
      when: manual
  script:
    - echo "Create package on demand"
```

`manual-package` in this example is added only to pipelines with source `web`. Note the difference from `when: manual`: `web` is the source that creates a pipeline from the UI, whereas `when: manual` configures a job so a user can click to run it manually after the pipeline has already been created. A job can appear in a push pipeline with `when: manual`; in that case, the source is still `push`.

## 6. Distinguishing easily confused sources

Some values have similar names but represent different mechanisms:

| Value | Meaning | Key distinction |
| --- | --- | --- |
| `web` | User runs a pipeline from the GitLab UI | Not synonymous with a `when: manual` job. |
| `trigger` | Pipeline run with a trigger token | Different from calling the Pipelines API. |
| `api` | Pipeline created via API | Different from trigger tokens and UI actions. |
| `pipeline` | Multi-project pipeline triggered from another project | Not a child pipeline in the same project. |
| `parent_pipeline` | Child pipeline triggered from a parent pipeline | Commonly used to filter jobs in child pipeline configurations. |
| `push` | Branch or tag push | Also check `CI_COMMIT_BRANCH` or `CI_COMMIT_TAG` to distinguish. |
| `merge_request_event` | Pipeline tied to a merge request event | Has dedicated merge request context; not inferred solely from branch name. |

For example, in a child pipeline, checking `CI_PIPELINE_SOURCE == "parent_pipeline"` is typically appropriate for selecting child pipeline jobs. In a multi-project pipeline, the source in the triggered project is `pipeline`. Do not mistakenly use `trigger` for either of those cases.

## 7. Observing source values when debugging

When unsure which source created a pipeline, you can add a temporary diagnostic job to print non-sensitive variables:

```yaml
show-pipeline-context:
  stage: test
  script:
    - echo "CI_PIPELINE_SOURCE=$CI_PIPELINE_SOURCE"
    - echo "CI_COMMIT_BRANCH=$CI_COMMIT_BRANCH"
    - echo "CI_COMMIT_TAG=$CI_COMMIT_TAG"
    - echo "CI_PIPELINE_ID=$CI_PIPELINE_ID"
```

Open the job log to inspect the values provided by GitLab. Never print access tokens, passwords, or secret variables in logs. Once the source is confirmed, you can remove the diagnostic job or keep it if it helps with pipeline support.

When a job does not appear, check in order:

1. Was the pipeline created? If not, check `workflow:rules`.
2. Does the `CI_PIPELINE_SOURCE` value match the `if` expression?
3. Which rule matched first? Subsequent rules are not evaluated after a match.
4. Do additional variables such as `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, or custom variables have the expected values?
5. Is there a `when: never` or another rule excluding the job?
6. If the pipeline is loaded from multiple files via `include`, inspect the merged configuration and the conditions applied to each source.

CI Lint supports validating syntax and simulating certain pipeline contexts. Combine linting with creating actual pipelines from representative sources such as push, merge request, schedule, and web to confirm the behavior.

## 8. Hands-on practice

Create a pipeline with a `lint` job running for both pushes and merge requests, a `security-scan` job running only for merge requests, and a `nightly-check` job running only for schedules. Create a pipeline schedule in GitLab to observe the `schedule` source; create a merge request to test the `merge_request_event` source; push a commit to test the `push` source.

Next, add `workflow:rules` to allow only branch pushes, tag pushes, merge requests, and schedules. Try running a pipeline from the UI and observe that the `web` source is excluded when not permitted. Add a rule for `web`, then run again to confirm the pipeline appears.

Finally, open a merge request from a branch, push another commit, and observe how many pipelines are created. Add the rule to skip branch pipelines when an open merge request exists, then compare the results. Note why `CI_PIPELINE_SOURCE` must be combined with `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, and `CI_OPEN_MERGE_REQUESTS` to accurately express repository policies.
