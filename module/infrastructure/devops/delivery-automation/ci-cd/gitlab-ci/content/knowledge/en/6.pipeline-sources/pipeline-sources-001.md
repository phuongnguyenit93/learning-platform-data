# Pipelines from Branch Pushes and Tags

GitLab can create a pipeline when a commit is pushed to a branch or when a new tag is pushed to the repository. Both cases have `CI_PIPELINE_SOURCE=push`, but they represent two different ref types and have different CI/CD variables. Identifying the pipeline type accurately helps the team run tests frequently on branches while packaging or releasing only when an appropriate version tag is present.

In the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, pipelines are defined using `.gitlab-ci.yml` to automate building, testing, packaging, and deployment. This lesson focuses on how GitLab creates pipelines from branch pushes and tag pushes, how to distinguish them using predefined variables, and how to use `workflow:rules` and `rules` to select the right jobs.

## 1. Push events and Git refs

Git stores content in commits; branches and tags are refs pointing to commits. When a ref is pushed to GitLab, GitLab can create a pipeline to process that commit.

- **Branch push:** a new commit is pushed to a branch such as `main`, `develop`, or `feature/login`. The pipeline typically runs source code checks, linting, unit tests, and builds.
- **Tag push:** a tag such as `v1.4.0` is created and pushed to the repository. Tags usually mark a version or release milestone. The pipeline can package the version, create release artifacts, publish images, or deploy according to the release policy.

```mermaid
flowchart TD
  A["Developer creates a commit or tag"] --> B["git push to GitLab"]
  B --> C{"Pushed ref"}
  C -->|Branch| D["Branch pipeline"]
  C -->|Tag| E["Tag pipeline"]
  D --> F["Checks, lint, tests, build"]
  E --> G["Version packaging, release checks"]
  F --> H["GitLab Runner executes jobs"]
  G --> H
```

For example, pushing changes to a branch:

```bash
git switch -c feature/login
git add .
git commit -m "Add login validation"
git push -u origin feature/login
```

GitLab receives the push to the `feature/login` branch and can create a branch pipeline for the newly pushed commit.

To mark a version, create a tag and push it:

```bash
git switch main
git pull --ff-only origin main
git tag -a v1.4.0 -m "Release v1.4.0"
git push origin v1.4.0
```

The `git tag -a` command creates an annotated tag pointing to the current commit; the `git push origin v1.4.0` command sends the tag to GitLab. A standard `git push` that pushes the current branch does not necessarily send local tags. Explicitly push the tag name or use `git push --tags` when you genuinely intend to send all missing tags.

Tags do not automatically carry version semantics based on syntax. Git allows arbitrary tag names such as `v1.4.0`, `release-candidate`, or `demo`. The team should agree on a naming convention, such as Semantic Versioning `vMAJOR.MINOR.PATCH`, so the pipeline can classify tags.

## 2. Distinguishing branch pipelines and tag pipelines with predefined variables

The `CI_PIPELINE_SOURCE` variable indicates which source created the pipeline. For both branch pushes and tag pushes, its value is `push`. Therefore, checking only `CI_PIPELINE_SOURCE == "push"` is not enough to distinguish the two pipeline types.

GitLab provides ref-related variables:

| Variable | Branch pipeline from push | Tag pipeline from push |
| --- | --- | --- |
| `CI_PIPELINE_SOURCE` | `push` | `push` |
| `CI_COMMIT_BRANCH` | Branch name, e.g., `main` | Not set in a tag pipeline |
| `CI_COMMIT_TAG` | Not set in a branch pipeline | Tag name, e.g., `v1.4.0` |
| `CI_COMMIT_REF_NAME` | Branch name | Tag name |
| `CI_COMMIT_SHA` | SHA of the commit being built | SHA of the commit the tag points to |
| `CI_COMMIT_REF_PROTECTED` | `true` if the ref is protected | `true` if the tag is protected |

Key points to remember:

- `CI_COMMIT_BRANCH` is only present in branch pipelines; this variable is not present in tag pipelines or merge request pipelines.
- `CI_COMMIT_TAG` is only present in pipelines running on a tag. You can use this variable to check for a tag and filter version names.
- `CI_COMMIT_REF_NAME` is present in both types, but its value can be either a branch name or a tag name. Do not rely on this variable alone to conclude whether the ref is a branch or a tag.
- `CI_PIPELINE_SOURCE=push` identifies a push event for both branches and tags.
- `CI_COMMIT_REF_PROTECTED` indicates whether the current ref is protected; this variable is useful when restricting release jobs.

There is an important distinction when writing conditions: `CI_COMMIT_BRANCH` can also be set in a scheduled pipeline running on a branch; `CI_COMMIT_TAG` can also be set in a scheduled pipeline configured to run on a tag. If the requirement is to run only when a user pushes a ref, combine the ref variable with `CI_PIPELINE_SOURCE == "push"`.

For example, the condition below matches only branch pushes:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
```

Condition matching only tag pushes:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
```

## 3. Controlling pipeline creation with workflow:rules

`workflow:rules` decides whether GitLab creates a pipeline. GitLab evaluates the workflow before evaluating jobs. If the workflow does not allow a pipeline source, no job can be added to that pipeline, even if a job has matching `rules`.

Rules in `workflow:rules` are evaluated in order. The first matching rule decides whether the pipeline is created or skipped; if no rule matches, the pipeline is not created. Therefore, place specific exclusion conditions before broader allow conditions.

The following example only allows pipelines created from push events:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never
```

This configuration allows both branch pipelines and tag pipelines because both have the `push` source. It also excludes other sources such as merge requests, schedules, Web/API, triggers, or child pipelines. Only use this configuration when the project scope genuinely requires pipelines from pushes only.

You can restrict pipelines to the default branch and tags:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
```

In this example, pushes to the default branch are accepted; tag pushes are also accepted; pushes to other branches are excluded. Workflow provides control at the pipeline level, while whether a specific job runs is still determined by the job's `rules`.

## 4. Selecting jobs with rules

`rules` decides whether a job is included in the pipeline and can also set `when`, `allow_failure`, `variables`, or `needs`. Rules are evaluated in order from top to bottom. When the first matching rule is encountered, GitLab uses that rule's result and does not evaluate subsequent rules. If no rule matches, the job is not added to the pipeline.

GitLab evaluates `rules` at pipeline creation time, before the runner executes any script. Therefore, a variable computed inside `script` cannot decide whether a job is added to that same pipeline; conditions must rely on variables and information already available at pipeline creation time.

For example, a single configuration file with a test job for branches and a packaging job for tags:

```yaml
stages:
  - verify
  - package

branch_checks:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - echo "Run checks for branch $CI_COMMIT_BRANCH"
    - ./scripts/test.sh

tag_package:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
  script:
    - echo "Package version $CI_COMMIT_TAG"
    - ./scripts/package.sh "$CI_COMMIT_TAG"
```

When pushing to a branch, `branch_checks` is added to the pipeline and `tag_package` is skipped. When pushing a tag, `tag_package` is added to the pipeline and `branch_checks` is skipped. Both jobs share the same `.gitlab-ci.yml`, but the ref conditions give them different work.

If you want to package only tags following Semantic Versioning in the form `vMAJOR.MINOR.PATCH`, you can use a regular expression:

```yaml
release_package:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG =~ /^v\d+\.\d+\.\d+$/'
  script:
    - ./scripts/package.sh "$CI_COMMIT_TAG"
```

The expression above matches `v1.4.0`, `v2.0.1`; it does not match `1.4.0`, `v1.4`, or `v1.4.0-rc.1`. If the team uses pre-release tags such as `v1.4.0-rc.1`, adjust the regex to match the chosen convention. GitLab uses RE2 for regular expressions in `rules:if`; do not use PCRE-only syntax such as lookbehinds or backreferences.

To ensure the release job only runs on protected tags, add the `CI_COMMIT_REF_PROTECTED` condition:

```yaml
publish_release:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG =~ /^v\d+\.\d+\.\d+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish.sh "$CI_COMMIT_TAG"
```

This condition only adds the job to the pipeline if the tag matches the format and is a protected tag. It supplements checks in YAML; permissions to create tags are controlled in GitLab's Protected tags settings.

## 5. Protecting release tags

A tag usually represents a tested or approved release version. If every member can create a tag named `v1.4.0`, the release pipeline could be triggered by a ref that bypassed the intended review process.

GitLab supports **Protected tags** to restrict who can create tags by specific name or wildcard pattern. For example:

| Protected tag rule | Matched tags |
| --- | --- |
| `v*` | `v1.0.0`, `v2.3.1`, `v1.4.0-rc.1` |
| `release-*` | `release-2026-12`, `release-candidate` |
| `v1.*` | `v1.0.0`, `v1.4.2` |

To configure this, a user with Maintainer or Owner permissions opens **Settings > Repository > Protected tags**, adds a name or wildcard, and selects the roles allowed to create tags. Permission to create protected tags also determines who can trigger CI/CD pipelines and perform job actions associated with that tag.

You can use `CI_COMMIT_REF_PROTECTED == "true"` in `rules` to require the running ref to be protected. However, a YAML condition does not replace Protected tags configuration. The team should combine:

- A clear tag naming convention, such as `vMAJOR.MINOR.PATCH`.
- A protected tag pattern matching release version names.
- Tag creation permissions granted only to the roles or groups responsible for releases.
- Release jobs checking both the tag name and protected status.
- Protected environments or deployment approval workflows if releasing to production requires additional controls.

Do not treat a tag name as proof that the source code has been reviewed. A tag points to a specific commit; before releasing, the team must verify that the commit has passed testing and the required approval workflow.

## 6. Avoiding duplicate pipelines when a merge request exists

A branch can both receive pushes and serve as the source branch of an open merge request. If the configuration allows both branch pipelines and merge request pipelines, a single push can create two pipelines. This increases runner wait times and can run resource-intensive jobs twice.

If the team wants to use merge request pipelines instead of branch pipelines once a branch has an open merge request, you can set the workflow as follows:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS && $CI_PIPELINE_SOURCE == "push"'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never
```

How it works:

1. Merge request pipelines are allowed when the source is `merge_request_event`.
2. Branch pipelines from pushes are blocked if the branch already has an open merge request.
3. Other push pipelines, including tag pushes, are allowed.
4. Other sources are excluded.

The `CI_PIPELINE_SOURCE == "push"` condition in the rule blocking branch pipelines is important. Pipelines triggered by trigger tokens or multi-project pipelines can run on a branch and have `CI_COMMIT_BRANCH`; the source condition helps avoid accidentally blocking those pipelines.

If a project only wants to run branch and tag pipelines, do not add a rule for merge requests. If a project needs merge request pipelines as well, design the workflow clearly to decide which pipeline type takes precedence when a branch has a merge request.

## 7. Notes on rules:changes for tags

`rules:changes` is commonly used to add a job only when files in a specific area change, such as running frontend tests only when the `frontend/` directory changes. For branch pipelines created from pushes, GitLab can compare the push changes to decide whether to include the job.

Tag pipelines do not have the same change-comparison context as branch pushes. When there is no suitable push event to compare against, `rules:changes` can evaluate to true and add the job to the tag pipeline. Therefore, do not rely solely on `rules:changes` to filter jobs on tags. Combine it with a tag condition or use `rules:changes:compare_to` with an explicit comparison ref if content comparison is needed.

For example, running frontend tests only when the pipeline is a branch push and there are changes in the frontend directory:

```yaml
frontend_test:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - frontend/**/*
  script:
    - ./frontend/run-tests.sh
```

In a tag pipeline, this job does not match because `CI_COMMIT_BRANCH` is not set. If you need a job on a tag based on changes compared to the default branch, explicitly specify `compare_to` and verify the result in the Pipeline Editor.

## 8. Complete example: branch testing and tag-based releases

Suppose the team wants to:

- Run lint and unit tests on every push to a branch.
- Package the version when pushing a tag in the `vMAJOR.MINOR.PATCH` format.
- Allow publishing only when the tag is protected.
- Prevent pipelines from other sources from being created in this sample configuration.

A configuration can start as follows:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never

stages:
  - verify
  - package
  - publish

branch_verify:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./scripts/lint.sh
    - ./scripts/test.sh

package_version:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG =~ /^v\d+\.\d+\.\d+$/'
  script:
    - ./scripts/package.sh "$CI_COMMIT_TAG"
  artifacts:
    paths:
      - dist/
    expire_in: 14 days

publish_version:
  stage: publish
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG =~ /^v\d+\.\d+\.\d+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish.sh "$CI_COMMIT_TAG"
```

Result breakdown:

| Event | Pipeline created? | Jobs added |
| --- | --- | --- |
| Push commit to `feature/login` | Yes | `branch_verify` |
| Push commit to `main` | Yes | `branch_verify` |
| Push protected tag `v1.4.0` | Yes | `package_version`, `publish_version` |
| Push non-SemVer tag `demo` | Yes | No jobs in this example |
| Run pipeline via New pipeline button (Web) | No | No pipeline because workflow only allows `push` |

In this example, the `demo` tag still creates a pipeline because `workflow` allows all push events, though no job matches its rules. If you want to exclude malformed tags right from the start, you can add a SemVer tag rule to `workflow` and a final `when: never` rule. That reduces empty pipelines and restricts pipeline sources right at creation time.

The `publish_version` job is added only when the tag both matches the version pattern and is protected. The team still needs to configure Protected tags to control who can create tags; YAML does not grant or revoke those permissions on its own.

## 9. Verification steps when a pipeline does not run as expected

When a push does not create a pipeline or a job does not appear, check in order:

1. **Verify the ref was pushed to the remote.** Check the branch or tag under GitLab Repository > Branches or Tags. A tag that exists only locally cannot trigger a pipeline on GitLab.
2. **Verify the pipeline source.** In the pipeline details, check whether the source is `push`, `web`, `schedule`, `merge_request_event`, or another source.
3. **Check ref variables.** Inspect `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_COMMIT_REF_NAME`, and `CI_COMMIT_REF_PROTECTED` in the pipeline context; do not assume branch variables exist in a tag pipeline.
4. **Read workflow rules.** If the pipeline is not created, check which rule allows or excludes that source. Workflow is evaluated before jobs.
5. **Read job rules.** If the pipeline exists but a job is missing, check rule ordering, conditions, regex expressions, and `when: never`.
6. **Check protected tags.** If a release job requires a protected ref, verify that the tag matches a protected pattern and the creator has the corresponding permission.
7. **Use CI Lint or Pipeline Editor.** Validate that the YAML is valid and check how GitLab parses rule expressions before pushing new configuration.

A common mistake is writing `if: '$CI_COMMIT_BRANCH'` for a job intended only for pushes. This condition can also evaluate to true for scheduled pipelines running on a branch. If the requirement is a push event, combine it with `CI_PIPELINE_SOURCE == "push"`. Similarly, tag schedules can have `CI_COMMIT_TAG`; combine with the source variable to distinguish schedules from tag pushes.

## 10. Branch and tag pipeline design checklist

- [ ] Clearly define which pipelines are allowed to be created using `workflow:rules`.
- [ ] Use `CI_PIPELINE_SOURCE == "push"` to identify push events.
- [ ] Use `CI_COMMIT_BRANCH` to identify branch pipelines and `CI_COMMIT_TAG` to identify tag pipelines.
- [ ] Do not use `CI_COMMIT_REF_NAME` alone to distinguish branches from tags.
- [ ] Order `rules` clearly; remember that the first matching rule determines the job.
- [ ] Agree on a tag convention, such as `vMAJOR.MINOR.PATCH`, and check the corresponding regex.
- [ ] Protect release tags with Protected tags and restrict who is allowed to create them.
- [ ] Check `CI_COMMIT_REF_PROTECTED` for jobs that must run on protected refs.
- [ ] Avoid running duplicate branch pipelines and merge request pipelines when an open merge request exists.
- [ ] Verify `rules:changes` behavior on tag pipelines and use `compare_to` when needed.
- [ ] Test branch pushes, valid tag pushes, invalid tags, and excluded pipeline sources before applying to production releases.

## 11. References

- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — `CI_PIPELINE_SOURCE` values, branch/tag identification variables, and how rules are evaluated.
- [The workflow keyword](https://docs.gitlab.com/ci/yaml/workflow/) — pipeline creation conditions, workflow evaluation order, and avoiding duplicate pipelines.
- [Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — meanings and scopes of `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_COMMIT_REF_NAME`, and `CI_COMMIT_REF_PROTECTED`.
- [Protected tags](https://docs.gitlab.com/user/project/protected_tags/) — restricting permissions to create, update, and delete tags, and their impact on CI/CD pipelines.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — syntax for `rules`, `rules:changes`, and related keywords.
