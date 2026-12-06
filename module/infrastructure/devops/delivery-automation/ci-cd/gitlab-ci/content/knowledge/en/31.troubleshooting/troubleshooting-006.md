# Missing Variables Due to Scope, Pipeline Source, or Unprotected Branches

In GitLab CI/CD, a variable may appear in one pipeline yet be missing in another, or be present only in certain jobs. Common scenarios include a deploy job reading `DEPLOY_TOKEN` when running on the main branch yet failing to find it in a merge request; one job having a configuration variable while the next job does not; or a production-only variable missing in a staging job.

To handle this properly, identify three things: where the variable is declared, which event created the pipeline, and which ref or environment the job is running on. GitLab injects a variable into a job only when its declaration source, scope, and protection conditions all match.

## Distinguishing Non-Existent Variables from Empty Variables

In scripts, both cases can produce the same symptom: the command using the variable receives an empty string. However, the causes differ:

- **Non-existent:** the variable was not provided to the job, usually due to wrong scope, protected ref, pipeline source, or variable-passing mechanism.
- **Present but empty:** the variable was declared, yet the value stored in GitLab or passed in is an empty string.
- **Present but misused:** a `File`-type variable holds the path to a temporary file, not the file contents; or the script references the wrong variable name.

You can check variable status without printing secret values:

```sh
if [ "${DEPLOY_TOKEN+x}" != "x" ]; then
  echo "DEPLOY_TOKEN was not provided to the job"
elif [ -z "$DEPLOY_TOKEN" ]; then
  echo "DEPLOY_TOKEN was provided but has an empty value"
else
  echo "DEPLOY_TOKEN has a value"
fi
```

Do not use `echo "$DEPLOY_TOKEN"`, `env`, `printenv`, or enable shell tracing to diagnose secrets. Those approaches can leak sensitive information into job logs.

## Scopes Determining Variable Presence in a Job

GitLab has multiple variable declaration sources. Each source has its own scope and propagation rules.

| Variable source | Applicable scope | What to check |
| --- | --- | --- |
| Instance, group, or project CI/CD variables | Projects or pipelines within the corresponding configuration scope | Was the variable created at the right level; do group variables apply to subgroups/projects |
| Pipeline-level YAML variables | Jobs inheriting default pipeline configuration variables | Is inheritance restricted by `inherit:variables` or `include` configuration |
| Job-level YAML variables | Only the job declaring the variable | Does the running job declare the variable; is the name cased differently |
| `rules:variables` | Job when the corresponding rule matches | Which rule matched and did it set the variable in that rule branch |
| Variables with environment scope | Jobs whose environment matches the scope | Does `environment:name` match the scope name or pattern |
| Variables from dotenv reports | Jobs receiving the dotenv artifact from the producer job | Was the artifact passed via `needs` or `dependencies` |
| Predefined variables | Depends on pipeline type, ref, and GitLab context | Does that variable exist in the current pipeline type |

Variables with identical names can override each other according to GitLab's precedence order. When one variable name is declared at multiple levels, check which source wins according to the documentation for your GitLab version. The easiest way to maintain configurations is to avoid reusing the same name for values with different purposes.

### Pipeline-level and job-level variables

Pipeline-level variables suit shared configuration:

```yaml
variables:
  APP_MODE: test
  IMAGE_NAME: registry.example.com/team/app

unit_test:
  stage: test
  script:
    - ./run-tests.sh "$APP_MODE"

build_image:
  stage: build
  variables:
    APP_MODE: build
  script:
    - ./build.sh "$APP_MODE" "$IMAGE_NAME"
```

In this example, `unit_test` uses `APP_MODE=test`; `build_image` has the job-level value `APP_MODE=build`. Job-level variables do not automatically become variables for all other jobs. If you need to pass data generated at runtime, use a dotenv artifact or an appropriate variable-passing mechanism.

A job can explicitly opt out of inheriting default YAML variables:

```yaml
deploy_isolated:
  inherit:
    variables: false
  variables:
    DEPLOY_REGION: ap-southeast-1
  script:
    - ./deploy.sh "$DEPLOY_REGION"
```

`inherit:variables: false` controls inheritance of default variables defined in YAML. When inspecting a job with this setting, check whether the variable it needs is declared only at the pipeline level. Variables configured separately in project, group, or instance settings still follow their own scope and precedence rules.

### Variables set only when a rule matches

`rules:variables` sets variables on a job only when the corresponding rule is selected:

```yaml
deploy:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      variables:
        TARGET_ENV: production
    - if: '$CI_COMMIT_BRANCH'
      variables:
        TARGET_ENV: staging
    - when: never
  script:
    - ./deploy.sh "$TARGET_ENV"
```

If the pipeline runs from a tag or merge request, these two conditions may not match as expected. In that case, the job may not be created, or `TARGET_ENV` may not be set by the intended rule. Inspect both job selection results and variable values in the merged configuration.

## Checking the Pipeline Creation Source

`CI_PIPELINE_SOURCE` shows where the pipeline originated. Common sources include `push`, `merge_request_event`, `schedule`, `web`, `api`, `trigger`, `parent_pipeline`, and `pipeline`. The same commit can run across different pipeline types, so do not assume every predefined variable exists everywhere.

| Context | Variables to check | Notes |
| --- | --- | --- |
| Branch pipeline created by push | `CI_COMMIT_BRANCH`, `CI_COMMIT_REF_NAME` | `CI_COMMIT_BRANCH` exists in branch pipelines; it is absent in tag or merge request pipelines |
| Tag pipeline | `CI_COMMIT_TAG`, `CI_COMMIT_REF_NAME` | Do not use `CI_COMMIT_BRANCH` to identify tags |
| Merge request pipeline | `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME`, `CI_MERGE_REQUEST_TARGET_BRANCH_NAME`, `CI_PIPELINE_SOURCE` | Use merge-request variables instead of assuming `CI_COMMIT_BRANCH` is present |
| Scheduled pipeline | `CI_PIPELINE_SOURCE`, `CI_COMMIT_BRANCH`, or `CI_COMMIT_TAG` depending on selected ref | Check which ref the schedule is configured against |
| Child pipeline | `CI_PIPELINE_SOURCE=parent_pipeline` | Conditions accepting only `push` will not match in a child pipeline |
| Multi-project downstream pipeline | `CI_PIPELINE_SOURCE=pipeline` | Needed variables must be passed via trigger config or declared in the target project |

For example, a job supporting only branch and merge request pipelines can declare conditions explicitly:

```yaml
inspect_ref:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - |
      case "$CI_PIPELINE_SOURCE" in
        merge_request_event)
          echo "Merge request source: ${CI_MERGE_REQUEST_SOURCE_BRANCH_NAME:-unknown}"
          echo "Merge request target: ${CI_MERGE_REQUEST_TARGET_BRANCH_NAME:-unknown}"
          ;;
        push)
          echo "Branch: ${CI_COMMIT_BRANCH:-unknown}"
          ;;
      esac
```

If a job is expected to run in a child pipeline, add a rule for `parent_pipeline` and explicitly identify which variables the child needs to receive. Do not turn every condition into a broad rule just so the job runs, as that could cause deployment jobs to run in unintended pipelines.

## Protected Variables and Protected Branches

A CI/CD variable marked **Protected** is provided only in eligible pipelines running on protected branches or protected tags. This is typically where production deploy tokens, signing keys, or release system credentials are stored.

If a job runs on an unprotected feature branch, protected variables will not appear. This can cause scripts to report a missing token even though the variable exists in project or group Settings.

When checking, verify:

1. The variable is marked Protected at the right project or group level.
2. The ref the pipeline is running on is configured as a protected branch or protected tag.
3. The pipeline actually uses the expected ref; tag pipelines and branch pipelines have separate protection rules.
4. For merge request pipelines, check conditions permitting protected variable access according to your GitLab version and project security settings. This access can depend on the protected status of both source and target branches, which project owns the branch, and the permissions of the user who created the pipeline.

**Masked** and **Protected** serve different purposes. Masked hides values when GitLab detects them in logs; Protected restricts which pipelines may receive the variable. Marking a variable Masked does not automatically make it available on unprotected branches.

For production secrets, keep variables Protected and run deployment jobs only on approved protected refs. Do not remove secret protection just to make a test branch pipeline pass.

## Environment Scope Must Match the Job

CI/CD variables can be restricted by environment scope, such as `production`, `staging`, or `review/*`. In that case, the job must declare an `environment` whose name matches the scope. A job that merely runs a deploy script without declaring `environment` may not receive environment-specific variables.

```yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  script:
    - ./deploy.sh "$STAGING_ENDPOINT"

deploy_review:
  stage: deploy
  environment:
    name: review/$CI_COMMIT_REF_SLUG
  script:
    - ./deploy-review.sh "$REVIEW_ENDPOINT"
```

For example, `STAGING_ENDPOINT` with scope `staging` matches the first job. `REVIEW_ENDPOINT` with scope `review/*` can apply to review environments whose names start with `review/`. If a job uses `environment:name: test` or omits `environment`, variables scoped to `staging` will not be selected.

When diagnosing, compare the job's exact `environment` value against the variable's scope in Settings. Pay attention to slashes, prefixes, wildcards, and dynamically generated environment names.

## Passing Variables Between Jobs and Pipelines

### Passing data generated inside a job with dotenv artifacts

Variables created in a shell command exist only within that process or job. To make them available to later jobs, write them to a dotenv report and pass the artifact:

```yaml
build_image:
  stage: build
  script:
    - echo "IMAGE_TAG=$CI_COMMIT_SHORT_SHA" > build.env
  artifacts:
    reports:
      dotenv: build.env

deploy_image:
  stage: deploy
  needs:
    - job: build_image
      artifacts: true
  script:
    - test -n "${IMAGE_TAG:-}"
    - ./deploy.sh "$IMAGE_TAG"
```

The `deploy_image` job receives `IMAGE_TAG` from `build_image`'s dotenv artifact. Without appropriate `needs` or `dependencies`, the artifact may not be downloaded by the receiving job. Check the filename, `KEY=value` format, artifact report configuration, and relationship between the two jobs.

Do not write secrets into dotenv artifacts unless access permissions, retention periods, and artifact protection flows have been explicitly designed. Normally, secrets should be supplied directly from CI/CD variables or an appropriate secrets manager.

### Passing variables to child pipelines

A child pipeline is a separate pipeline. A condition based on `CI_PIPELINE_SOURCE=push` in the child configuration will not match as it does in the parent pipeline. Additionally, needed variables must be forwarded or declared where the child pipeline can access them.

```yaml
run_child:
  trigger:
    include: child-pipeline.yml
    forward:
      yaml_variables: true
      pipeline_variables: false
  variables:
    CHILD_TARGET: test
```

`forward` controls which groups of YAML variables and pipeline variables are forwarded. Forward only what the child needs; overly broad forwarding can expose or overwrite values unexpectedly. For multi-project pipelines, also check variables declared in the target project and permissions of the triggering pipeline.

## Systematic Diagnostic Workflow

When a job reports a missing variable or receives an empty value, follow these steps in order:

1. **Confirm whether the job ran.** Check `workflow:rules`, `rules`, legacy `only/except`, and job status. A job not being created or being skipped is a pipeline condition issue, not a script variable-reading bug.
2. **Identify pipeline type and ref.** Inspect `CI_PIPELINE_SOURCE` and the running branch or tag. Cross-check against predefined variables used by the script, especially for merge requests, tags, and child pipelines.
3. **Check the variable's declaration source.** Look for the variable in project, group, instance, or YAML. Confirm exact spelling, casing, variable type, and stored value.
4. **Check Protected status.** If the variable is protected, confirm the pipeline ref is protected and check merge request pipeline-specific rules.
5. **Check environment scope.** Compare the variable's scope against `environment:name` on the job. Confirm the job actually declares `environment` when needed.
6. **Check inheritance and variable passing.** Inspect `inherit:variables`, `rules:variables`, `trigger:forward`, `needs`, `dependencies`, and dotenv artifacts.
7. **Check overrides and usage.** Look for identically named variables across levels, distinguish missing from empty, check shell syntax, and confirm whether a `File`-type variable is being used as a path.
8. **Verify with safe logs.** Print only variable names, presence status, or controlled messages. Never print secrets, full environments, or enable `CI_DEBUG_TRACE` on pipelines containing sensitive data.

CI Lint and merged pipeline configuration views help detect syntax errors, `include` contents, rules, and YAML variables. They do not replace checking variables configured in Settings, protected status, environment scope, or actual permissions at job runtime.

## Common Symptoms and Resolutions

| Symptom | Possible cause | Resolution direction |
| --- | --- | --- |
| Secret exists on main branch yet missing on feature branch | Variable is marked Protected | Check ref protection status; keep production secrets restricted to trusted refs |
| Variable exists in push pipelines yet missing in merge requests | Script uses `CI_COMMIT_BRANCH` or rules match only `push` | Use `CI_MERGE_REQUEST_*` variables and write separate rules for `merge_request_event` |
| Variable exists in deploy job yet missing in test job | Variable is declared only at job level or created in deploy job's shell | Move shared config to pipeline level or pass data via dotenv artifact |
| Environment-specific variable missing | Environment scope mismatch or job omits `environment` | Align scope with `environment:name` |
| Variable exists in parent pipeline yet missing in child | Variable not forwarded or child has different pipeline source | Configure `trigger:forward` and check the child's `CI_PIPELINE_SOURCE` |
| Variable name exists yet script receives empty string | Stored value is empty, overridden by another source, or referenced incorrectly | Check sources and precedence order; use presence checks without printing values |
| Command cannot read File-type variable contents | Variable contains a temporary file path | Pass the variable path to tools expecting a file, e.g., `--config "$CONFIG_FILE"` |

## Practice: Fixing a Deploy Job Missing a Token

Suppose a project has `PROD_DEPLOY_TOKEN` configured as Protected with environment scope `production`. The following job fails when triggered from a merge request:

```yaml
deploy_production:
  stage: deploy
  script:
    - ./deploy.sh "$PROD_DEPLOY_TOKEN"
```

The job does not declare the `production` environment, so the production-scoped variable is not selected. Meanwhile, a merge request pipeline may not satisfy protected variable access requirements. Update the configuration so the job runs only on pushes to the protected default branch and declares the environment explicitly:

```yaml
deploy_production:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  environment:
    name: production
  script:
    - |
      if [ -z "${PROD_DEPLOY_TOKEN:-}" ]; then
        echo "Missing PROD_DEPLOY_TOKEN; check protected ref and environment scope"
        exit 1
      fi
      ./deploy.sh "$PROD_DEPLOY_TOKEN"
```

After fixing, confirm the default branch is actually marked protected, the variable is created in the right project or group, the Protected flag is enabled, and the environment scope is `production`. Test the pipeline on the protected default branch. Merge request pipelines should run tests and do not need to receive production deployment tokens.

## Safe Operational Principles

- Place secrets at the project or group level matching ownership and usage scope; restrict with Protected and environment scope when needed.
- Use distinct variable names per environment, such as `STAGING_API_URL` and `PRODUCTION_API_URL`, to reduce accidental overrides.
- Use predefined variables matching the pipeline type; do not assume push variables always exist in merge request, tag, or child pipelines.
- Pass data between jobs using explicitly scoped artifacts; forward only variables downstream actually needs.
- Check existence and emptiness without printing secret values. Restrict log and artifact read permissions according to project policy.
- Whenever changing scope or protected settings, re-test pipelines in every relevant context: push, merge request, tag, schedule, and downstream.

## Self-Check Questions

1. Why might `CI_COMMIT_BRANCH` be absent in a merge request pipeline? Which variables should be used to read source and target branch names?
2. Why might a variable marked Protected be missing in a pipeline running on a feature branch? Can Masked replace Protected?
3. Why does a job need to declare `environment:name` when using variables with an environment scope?
4. If job A creates `IMAGE_TAG` in its shell and job B needs to use it, why is `export IMAGE_TAG=...` in job A insufficient? Describe how to use a dotenv artifact.
5. When a child pipeline does not receive a parent pipeline's variables, which configurations should be checked?

When answering, explicitly state the variable source, pipeline type, ref, environment, and data-passing mechanism. Those are the five points that isolate most missing-variable issues in GitLab CI/CD.
