# Instance, Group, Project, Pipeline, and Job Variables

A GitLab CI/CD pipeline often requires configuration values such as environment names, runtime versions, registry addresses, feature flags, or authentication credentials. GitLab provides multiple places to declare variables: at the instance, group, project, pipeline, and individual job levels. Choosing the right scope helps reuse configurations, restrict access, and prevent values from being overridden unexpectedly.

This lesson belongs to the **Variables and Inputs** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module practices designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also need to know how to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on variable scopes and precedence in a pipeline.

## Objectives

After this lesson, you will be able to:

- Distinguish between instance, group, project, pipeline, and job variables.
- Determine which projects and jobs receive variables from each scope.
- Explain precedence when the same variable name is declared in multiple places.
- Declare default variables at the pipeline YAML level and override them at the job level.
- Restrict variables by environment and protected refs.
- Choose where to store regular configuration, secrets, and pipeline input parameters.

## 1. Variable scope and usage timing

A CI/CD variable is a name-value pair injected into a job's environment for scripts to use. For example:

```yaml
build_app:
  stage: build
  script:
    - echo "Building for $APP_ENV"
```

If `APP_ENV` has been declared and provided to the job, the shell can read its value using the `$APP_ENV` syntax. GitLab evaluates the pipeline configuration before the runner executes the job; variables can come from GitLab settings, YAML declarations, or values passed when creating the pipeline.

Two concepts must be kept separate:

- **Scope:** where a variable is configured and which projects/jobs can receive it.
- **Precedence:** if multiple variables with the same name are present in a job, which value wins.

A group-level variable can be inherited by multiple projects, but a project-level variable with the same name has higher precedence. A variable passed when creating a pipeline can override a project-level variable. Therefore, knowing where a variable is declared is not enough; you also need to understand precedence.

## 2. Instance-level variables

Instance-level variables are configured by a GitLab administrator across the entire instance. They can be made available to multiple projects on the instance according to policies and applicability conditions. This is the right place for shared organizational configuration values, such as non-sensitive internal service URLs or standard registry names.

For example, an administrator configures:

| Key | Example Value | Purpose |
| --- | --- | --- |
| `ORG_CONTAINER_REGISTRY` | `registry.example.internal` | Shared container registry |
| `ORG_BUILD_REGION` | `ap-southeast-1` | Default build region |

Projects can use these variables in jobs:

```yaml
inspect_environment:
  script:
    - echo "Registry: $ORG_CONTAINER_REGISTRY"
    - echo "Build region: $ORG_BUILD_REGION"
```

**When to use:** values that are genuinely shared across multiple groups/projects and centrally controlled by administrators.

**Important notes:** a broad scope increases the number of projects that can receive the variable. Do not put a secret intended for a single application at the instance level unnecessarily. Administrators should review project permissions, environment scopes, and protected settings before exposing sensitive variables.

## 3. Group-level variables

Group-level variables are configured on a GitLab group and are inherited by projects in that group as well as subgroups. This is an appropriate scope when multiple repositories within the same unit or product share a common value.

For example, the `payments` group contains projects `checkout-api`, `billing-worker`, and subgroup `fraud`. The group can declare:

| Key | Example Value | Using Projects |
| --- | --- | --- |
| `PAYMENTS_TEST_ENDPOINT` | `https://test.payments.internal` | Projects in the group if environment scope matches |
| `PAYMENTS_IMAGE_PREFIX` | `registry.example.internal/payments` | Projects that package images |

If both a parent group and a subgroup declare the same key, the value in the subgroup closer to the project has higher precedence than the value in the parent group. This allows a subteam to customize configuration within its own scope.

**When to use:** multiple projects in the same group need shared configuration, without sharing it across the entire instance.

**Important notes:** projects in the group can receive inherited variables. Check the group/subgroup hierarchy, member permissions, and environment scope before storing secrets at this level.

## 4. Project-level variables

Project-level variables are configured in a project's Settings. They apply only to that project (and its jobs according to variable conditions). This is the right place for project-specific configuration such as application names, dedicated endpoints, project deployment tokens, or credentials for a private registry.

For example, the `checkout-api` project can declare:

| Key | Example Value | Purpose |
| --- | --- | --- |
| `SERVICE_NAME` | `checkout-api` | Service name |
| `STAGING_NAMESPACE` | `checkout-staging` | Staging deployment namespace |
| `STAGING_DEPLOY_TOKEN` | secret value | Staging deployment credential |

Jobs use the variables:

```yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  script:
    - ./scripts/deploy.sh "$SERVICE_NAME" "$STAGING_NAMESPACE"
```

A project variable has higher precedence than group and instance variables with the same name. Consequently, a project can customize organizational defaults without modifying higher-level configurations.

**When to use:** values belonging solely to one repository or application.

**Important notes:** place secrets at the project level rather than group/instance when only that project needs them. Set `Protected`, `Masked`, or `Hidden` appropriately for the purpose, while restricting environment scope and variable management permissions. Masking hides values in logs under conditions supported by GitLab; it does not stop job scripts from reading variables provided to them.

## 5. Pipeline-level variables

Pipeline variables are variables provided when creating or controlling a pipeline. They commonly come from:

- User input when running a pipeline manually in the GitLab UI.
- The pipeline creation API.
- Trigger tokens.
- Pipeline schedules.
- Upstream pipelines passing variables to downstream pipelines.
- Values entered by a user when running a manual job.

For example, an operator runs a pipeline and passes `TARGET_ENV=staging`. The job can use that value:

```yaml
deploy:
  stage: deploy
  script:
    - echo "Deploy target: $TARGET_ENV"
    - ./scripts/deploy.sh "$TARGET_ENV"
```

Pipeline variables have higher precedence than project, group, instance, and `.gitlab-ci.yml` variables. Therefore, users permitted to pass variables can alter pipeline behavior if scripts use those values. Restrict permission to use pipeline variables with appropriate project/group settings and review who can run pipelines, triggers, or API calls.

Do not use pipeline variables as a way to pass arbitrary secrets. If a parameter only allows a specific set of values, validate the value before using it in a script. For newly designed pipelines, consider using CI/CD inputs to declare parameters with types, descriptions, and valid choices instead of letting callers pass arbitrary variable names. Inputs and variables are distinct mechanisms; inputs are referenced using input syntax in configuration, whereas variables are injected into the job environment.

## 6. Job-level variables and default variables in `.gitlab-ci.yml`

In YAML, you can declare `variables` at the top level to define default values for jobs. An individual job can declare its own `variables` to change values used within that job's scope.

```yaml
variables:
  NODE_ENV: "test"
  LOG_LEVEL: "info"
  BUILD_CONFIGURATION: "Release"

unit_tests:
  stage: test
  variables:
    LOG_LEVEL: "debug"
  script:
    - echo "Environment: $NODE_ENV"
    - echo "Log level: $LOG_LEVEL"
    - npm test

package_app:
  stage: package
  variables:
    NODE_ENV: "production"
  script:
    - echo "Environment: $NODE_ENV"
    - npm run package
```

In the example:

- Top-level `NODE_ENV`, `LOG_LEVEL`, and `BUILD_CONFIGURATION` are default values for jobs.
- `unit_tests` overrides `LOG_LEVEL` to `debug` only within that job.
- `package_app` overrides `NODE_ENV` to `production` only within the packaging job.
- Other jobs continue using default values unless overridden by a higher-precedence variable with the same name.

Variables declared in a job apply only to that job. They are not automatically shared with other jobs. If you need to pass values generated during a pipeline run, use a dotenv report artifact or another suitable data-passing mechanism; do not assume shell variables from one job will appear in the next job.

### Disabling inheritance of default YAML variables

A job can disable inheriting default variables declared at the top level of `.gitlab-ci.yml`:

```yaml
variables:
  GLOBAL_LOG_LEVEL: "info"
  GLOBAL_REGION: "ap-southeast-1"

deploy_isolated:
  inherit:
    variables: false
  variables:
    DEPLOY_REGION: "ap-southeast-1"
  script:
    - ./scripts/deploy.sh
```

`inherit:variables: false` prevents the job from receiving default variables declared at the top level in YAML. It is not a mechanism to disable all variables: predefined variables and variables provided from Settings or the pipeline may still be injected into the job according to their permissions and conditions. Use this option when you want a job to inherit only a selected set of YAML variables or not receive global defaults.

## 7. Precedence when variable names collide

If the same variable name appears in multiple places, GitLab selects the value based on precedence. The table below summarizes the typical order from highest to lowest in current GitLab CI/CD configurations; policy variables are managed at a higher level than standard sources.

| Order | Variable Source | Example |
| ---: | --- | --- |
| 1 | Pipeline execution policy variables | Variables applied by a pipeline execution policy |
| 2 | Scan execution policy variables | Variables applied by a scan execution policy |
| 3 | Pipeline variables | Variables passed via UI, API, trigger, schedule, downstream, or manual job |
| 4 | Project variables | Project Settings |
| 5 | Group variables | Group Settings; subgroups closer to the project take precedence over parent groups |
| 6 | Instance variables | Instance-level Settings |
| 7 | Dotenv report variables | Variables exported from a dotenv report artifact |
| 8 | Job-level YAML variables | `variables` inside a job definition |
| 9 | Top-level YAML variables | `variables` at the top level of `.gitlab-ci.yml` |
| 10 | Deployment variables | Variables provided by GitLab for deployment jobs/environments |
| 11 | Predefined variables | Such as `CI_COMMIT_SHA`, `CI_PIPELINE_ID`, `CI_JOB_ID` |

A few examples to illustrate the order:

**Example 1: project overrides group and instance.** If `DEPLOY_REGION` has value `global` at the instance level, `asia` at the group level, and `singapore` at the project level, the job receives `singapore` unless overridden by a higher-precedence source.

**Example 2: pipeline variable overrides project.** If the project declares `TARGET_ENV=staging` but the user running the pipeline passes `TARGET_ENV=review`, the job receives `review`. This can be useful for valid parameters, but dangerous if scripts trust the value without validation.

**Example 3: job YAML does not override project variable.** If project Settings has `LOG_LEVEL=warn` while job YAML declares `LOG_LEVEL=debug`, the project value takes precedence. Job-level YAML only overrides top-level YAML when no higher-precedence source uses the same name.

This order determines which value wins when multiple sources provide the same key. It does not mean every variable source is always present in every job. Protected conditions, environment scope, permissions, pipeline source, and inheritance settings still determine whether a variable is provided at all.

## 8. Environment scope and protected variables

A variable can be restricted by environment scope. For example, the same key `DEPLOY_TOKEN` can have different values for `staging` and `production`:

| Key | Environment scope | Value |
| --- | --- | --- |
| `DEPLOY_TOKEN` | `staging` | Staging token |
| `DEPLOY_TOKEN` | `production` | Production token |

Jobs must declare the corresponding environment for GitLab to apply the variable with a matching scope:

```yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  script:
    - ./scripts/deploy.sh "$DEPLOY_TOKEN"

deploy_production:
  stage: deploy
  environment:
    name: production
  script:
    - ./scripts/deploy.sh "$DEPLOY_TOKEN"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Declaring an environment scope does not by itself create approval gates or protect runners. For production, combine protected variables, protected branches/tags, protected environments, and deployment approvals according to organizational policy. Prevent untrusted test jobs from declaring the `production` environment to obtain production credentials.

## 9. Choosing where to declare variables

| Need | Suitable Scope | Reason |
| --- | --- | --- |
| Standard value shared across the entire GitLab instance | Instance | Centralized management, broad scope |
| Configuration shared across projects in the same unit | Group | Inherited by projects and subgroups |
| Endpoint or token specific to one application | Project | Scoped to a single project |
| Parameter that varies per pipeline run | Pipeline | Caller provides value when creating the pipeline |
| Default value for all jobs in a repository | Top-level YAML | Located close to pipeline config, easy to review with `.gitlab-ci.yml` |
| Value used only in a single job | Job-level YAML | Limits scope and avoids affecting other jobs |
| Different credentials per environment | Environment-scoped variable | Supplies the right value for staging/production |

A useful principle is to place variables at the smallest scope that meets the usage need. Shared values belong at the group or instance level; application-specific config belongs at the project level; job defaults belong in YAML; per-run parameters should use pipeline variables or appropriate CI/CD inputs.

## 10. Practice: tracing a variable across multiple scopes

Suppose a project has the following configurations:

| Declaration location | Key | Value |
| --- | --- | --- |
| Instance | `APP_ENV` | `shared` |
| Group | `APP_ENV` | `team` |
| Project | `APP_ENV` | `project` |
| Top-level `.gitlab-ci.yml` | `APP_ENV` | `yaml-default` |
| Job `unit_tests` | `APP_ENV` | `test` |
| Pipeline run | `APP_ENV` | `review` |

Job:

```yaml
variables:
  APP_ENV: "yaml-default"

unit_tests:
  stage: test
  variables:
    APP_ENV: "test"
  script:
    - echo "$APP_ENV"
```

If the pipeline run passes `APP_ENV=review`, the job prints `review` because pipeline variables take precedence over project, group, instance, and YAML variables. If no variable is passed from the pipeline, the job receives `project` because project variables outrank group, instance, and YAML. If the project variable is deleted, the group variable is used; if there is no group variable, the instance variable is used. Only when there are no Settings sources or higher-precedence sources does the job use the value `test` from the job YAML.

To practice, try removing each source in order and observing the job log. Do not use sensitive values in examples; logs should only print non-secret test variables.

## 11. Common pitfalls

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Job receives a different value than YAML | A project/group/instance or pipeline variable with the same name has higher precedence | Check duplicate keys in Settings and pipeline creation sources |
| Project does not receive group variable | Project is not in the group, environment scope does not match, or variable is restricted by protected setting | Check group membership, scope, and protected refs |
| Group variable is unexpectedly overridden | Project or a subgroup closer to the project declares the same key | Review inheritance levels and rename variables if they represent different things |
| Job does not see top-level YAML variable | Job sets `inherit:variables: false` or variable is not declared in the applied configuration | Check `inherit` and job configuration |
| Manual pipeline changes job behavior | Runner passed a pipeline variable with the same name as a Settings variable | Restrict pipeline variable permissions and validate parameters |
| Production credential appears in test job | Secret was declared at too broad a scope or environment/protected scope is misconfigured | Narrow the scope, protect refs, and separate release runners/jobs |
| Variable is not expanded as expected | Value contains another variable reference or expansion is not enabled/supported in that source | Check how expansion works for that variable type and use shell expansion where appropriate |

Do not reuse the same key for two different meanings unless overriding is intended. Names such as `APP_ENV`, `DEPLOY_TARGET`, or `REGISTRY_HOST` should have consistent meanings. If a job needs a separate value, use a distinct key or make an intentional override with a clear explanation.

## Completion checklist

- [ ] Can distinguish instance, group, project, pipeline, and job variables.
- [ ] Know that group variables are inherited by subgroups/projects and subgroups closer to the project take precedence.
- [ ] Can explain how project and pipeline variables override values from lower-precedence scopes.
- [ ] Know that top-level YAML variables are defaults and job-level YAML can override them.
- [ ] Understand that `inherit:variables: false` only controls inheritance of YAML default variables.
- [ ] Know how to select environment scope and protected settings for per-environment variables.
- [ ] Can distinguish CI/CD variables from CI/CD inputs.
- [ ] Can identify the overriding source when a job receives an unexpected value.

When you understand variable scopes and precedence, you can organize pipeline configurations by the right unit of usage, reduce unintended overrides, and restrict secrets to the jobs that truly need them.
