# Precedence Order and How to Find the Source of an Effective Value

In GitLab CI/CD, the same variable name can be declared in many places: in the **.gitlab-ci.yml** file, in project, group, or instance Settings, in pipeline schedules, or when a user starts a job. When a job executes, GitLab must choose a single value to inject into the environment. Without understanding precedence, you might see a job use **production** even though YAML specifies **staging**, or a variable might not appear because protection conditions and environment scopes do not match.

This lesson explains CI/CD variable precedence, distinguishes declaration sources from the conditions that make a variable present, and provides a workflow for tracing the effective value without exposing secrets.

## 1. Why can the same variable name yield multiple values?

Suppose a pipeline declares a default value:

~~~yaml
variables:
  DEPLOY_TARGET: "staging"

deploy:
  stage: deploy
  script:
    - printf 'Deploy target: %s\n' "$DEPLOY_TARGET"
~~~

In the project, a Maintainer might have created a CI/CD variable named **DEPLOY_TARGET** with the value **production**. When the job runs, GitLab selects the value from the project because project variables have higher precedence than default variables at the top level of **.gitlab-ci.yml**. As a result, the log displays **production**.

This does not mean GitLab randomly changes variables. Multiple sources are merged into the job environment, and then the higher-precedence source wins when multiple sources declare the same name. Therefore, to find the root cause, you need to check the variable name, declaration source, applicability scope, and precedence order.

## 2. CI/CD variable precedence

According to current GitLab documentation, the order from highest to lowest is as follows:

| Order | Source | Scope and notes |
|---:|---|---|
| 1 | Variables from pipeline execution policies or scan execution policies | Apply only to jobs added to the pipeline by the policy. |
| 2 | Variables entered when running a manual job | Values entered by the user when manually triggering the job. |
| 3 | Pipeline variables | Includes values from Run new pipeline, pipeline schedules, Pipelines API, Triggers API, push option `ci.variable`, and upstream pipelines. |
| 4 | Project variables | Variables configured in project Settings. |
| 5 | Group variables | Variables from groups and subgroups; on name collision, the subgroup closest to the project takes precedence. |
| 6 | Instance variables | Variables configured at the Self-Managed or Dedicated GitLab instance level. |
| 7 | Dotenv report variables | Variables exported from another job and passed via `needs` or `dependencies` relationships. |
| 8.1 | `rules:variables` in a job | Values declared in a job's matching rule. |
| 8.2 | `variables` in a job | Job-specific variables in `.gitlab-ci.yml`. |
| 8.3 | `workflow:rules:variables` | Variables set by a matching workflow rule. |
| 8.4 | Top-level `variables` in the file | Default values shared across jobs, unless overridden by a higher-precedence source. |
| 9 | Deployment variables | Variables provided by GitLab for jobs associated with a deployment environment. |
| 10 | Predefined variables | Built-in variables such as `CI_COMMIT_SHA`, `CI_JOB_ID`, and `CI_PIPELINE_SOURCE`. |

Items 8.1 through 8.4 represent the order within the group of variables declared in **.gitlab-ci.yml**. When the same name appears in multiple sources, the higher-precedence value replaces the lower one. Certain special predefined variables such as **CI_ENVIRONMENT_ID**, **CI_ENVIRONMENT_SLUG**, **CI_ENVIRONMENT_URL**, and **CI_PAGES_URL** cannot be overridden.

Keep three points in mind when reading the table:

- **Higher-precedence sources win.** For example, a pipeline variable can override a project variable; a project variable can override a group variable and variables declared in YAML.
- **The source must actually apply to the job.** A protected variable is not present in a pipeline running on an unprotected branch; a variable whose environment scope does not match the environment also will not provide the expected value.
- **Not all input values are CI/CD variables.** GitLab inputs and secrets from external secrets managers follow separate mechanisms and do not participate in this same precedence table.

## 3. Distinguishing variable levels in YAML

In **.gitlab-ci.yml**, you can declare variables at the top level, in a job, in **workflow:rules**, or in a job's **rules**. For example:

~~~yaml
workflow:
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      variables:
        DEPLOY_TARGET: "production"
    - if: '$CI_COMMIT_BRANCH'
      variables:
        DEPLOY_TARGET: "review"
    - when: never

variables:
  DEPLOY_TARGET: "staging"

deploy:
  stage: deploy
  variables:
    DEPLOY_TARGET: "job-default"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      variables:
        DEPLOY_TARGET: "main-release"
    - if: '$CI_COMMIT_BRANCH'
      when: manual
    - when: never
  script:
    - printf 'Target selected for this job: %s\n' "$DEPLOY_TARGET"
~~~

In the example, **workflow:rules** sets values per branch. The **deploy** job has its own variables, and its first rule can set a variable for the default branch case. When the job rule matches, **rules:variables** has higher precedence than job **variables**; both outrank **workflow:rules:variables** and top-level defaults.

If the project has a CI/CD variable named **DEPLOY_TARGET**, the project variable still has higher precedence than all YAML sources in the example. Therefore, reading **.gitlab-ci.yml** alone is not enough to determine the final value.

**rules:variables** only apply when the corresponding rule matches. The rules list is evaluated top-to-bottom and stops at the first matching rule; if that rule does not set a variable, GitLab does not continue looking for variables in subsequent rules. Place specific conditions before general ones and avoid declaring the same variable name in multiple rules unless necessary.

## 4. Project, group, and instance variables

Variables stored in the GitLab UI are suitable for centrally managed configuration. They also have attributes that affect whether a variable appears in a job:

| Attribute | Meaning when tracing |
|---|---|
| Key | Variable name. Check exact uppercase, lowercase, and underscore characters. |
| Type: Variable or File | Variable injects the value as an environment variable. File writes the value to a temporary file and the environment variable contains the path to that file. |
| Environment scope | Only provides the variable to environments matching the selected name or pattern. |
| Protect variable | Only provides the variable to pipelines on protected branches or protected tags, plus merge request cases configured as allowed. |
| Visibility | Visible, Masked, or Masked and hidden determine whether the value can be viewed and whether it is masked in logs. |
| Expand variable reference | Determines whether the value references and expands other variables, if configuration and visibility allow. |

### Precedence across levels

On name collision, project variables beat group variables; group variables beat instance variables. If the same name is set in a parent group and multiple subgroups, the variable in the subgroup closest to the project is chosen. For example:

~~~text
Platform group:       API_ENDPOINT = https://api.platform.example
  Payments subgroup: API_ENDPOINT = https://api.payments.example
    Checkout project: (API_ENDPOINT not declared)
~~~

Jobs in the Checkout project receive the value from the Payments subgroup because it is the subgroup closest to the project. If the Checkout project declares a variable with the same name itself, the project variable will win.

### Environment scope and protected branches

A variable may have a value in Settings yet not appear in a job:

- The **PROD_TOKEN** variable is marked Protect variable, but the pipeline runs on an unprotected feature branch.
- The **API_ENDPOINT** variable has an environment scope of **production**, but the job does not declare the corresponding environment or the environment name does not match.
- The variable was created in another group outside the project's inheritance tree.
- The job is running in a fork or merge request whose policy does not grant access to the parent project's variables.

When investigating, do not search only by variable name. Check the group containing the project, protected branches/tags, the job's environment, and the type of pipeline running.

## 5. Pipeline variables and runtime-entered values

Pipeline variables have high precedence. They can be passed via **Build > Pipelines > New pipeline**, schedules, APIs, triggers, push options, or upstream pipelines. This is useful when you need to change a run parameter without modifying a commit, but it can also cause values to differ from defaults in YAML or Settings.

For example, a project has **DEPLOY_TARGET=production** and YAML has **DEPLOY_TARGET=staging**, but a user starts a pipeline and enters **DEPLOY_TARGET=canary**. The job receives **canary** because pipeline variables outrank project and YAML variables.

Starting from GitLab 17.7, GitLab recommends using **pipeline inputs** instead of passing pipeline variables where appropriate. Inputs are typed parameters with a declared contract; they are not CI/CD variables and do not participate in the precedence table. GitLab substitutes an input with its value when creating the pipeline, so project, group, or instance variables cannot override an input. For pipelines requiring controlled inputs, define inputs explicitly and restrict permission to use pipeline variables according to project policy.

Do not use pipeline variables to let users arbitrarily override critical variables such as **CI_COMMIT_SHA**, **CI_PIPELINE_SOURCE**, or sensitive deployment environment variables. Overriding predefined variables can cause pipelines to behave unexpectedly.

## 6. Dotenv reports passing values from earlier jobs

A job can write **KEY=value** pairs to a dotenv file and export that file as a report. Subsequent jobs receive these variables when declaring appropriate **needs** or **dependencies** relationships.

~~~yaml
stages:
  - build
  - deploy

build_package:
  stage: build
  script:
    - echo "APP_VERSION=2.4.0" > build.env
    - echo "PACKAGE_CHANNEL=beta" >> build.env
  artifacts:
    reports:
      dotenv: build.env

deploy_package:
  stage: deploy
  needs:
    - job: build_package
      artifacts: true
  script:
    - printf 'Deploy version %s from channel %s\n' "$APP_VERSION" "$PACKAGE_CHANNEL"
~~~

The **deploy_package** job receives **APP_VERSION** and **PACKAGE_CHANNEL** from the dotenv report of **build_package**. Dotenv variables have higher precedence than variables declared in YAML, but lower precedence than instance, group, project, and pipeline variables. Therefore, if the project already defines **APP_VERSION=2.3.0**, the project value beats **2.4.0** from the dotenv report.

Only jobs with an appropriate artifact-passing relationship receive dotenv variables. If a downstream job does not declare **needs** or **dependencies** to fetch the report, the variables might not appear. Dotenv reports are suitable for passing metadata generated within the pipeline; do not use them as a secrets store or to pass sensitive data.

## 7. Secrets and inputs are not in the same precedence table

GitLab has two mechanisms that must be distinguished from CI/CD variables:

**External secrets** are fetched by the Runner from a secret manager when the job runs. Their values do not belong to the precedence order in the CI/CD variables table. Manage access permissions and secret lifecycles in the secrets management system; do not rely on reusing variable names to control precedence between a secret and a CI/CD variable.

**Inputs** are configuration parameters substituted when GitLab creates a pipeline or component. They have types, descriptions, and may have default values or valid options. An input is not an environment variable until used in configuration; to pass its value to a job, the configuration must map it to a variable or appropriate usage site. A CI/CD variable with the same name does not change an input's value.

If a sensitive value needs to be provided to a job, prefer a secrets manager or a CI/CD variable with appropriate protection, visibility, and environment scope. Do not hardcode secrets directly in **.gitlab-ci.yml**, dotenv files, or input default values.

## 8. Workflow to find the source of an effective value

When a job receives a value different from what you expected, trace it in the following order:

1. **Record the job's context.** Identify the project, branch or tag, pipeline source, environment, job name, and execution time. These details determine which protected, environment-scoped, and pipeline variables can apply.
2. **Search all declarations with the same name.** Search **.gitlab-ci.yml** and included files: top-level variables, **workflow:rules:variables**, job **variables**, and **rules:variables**. Also check inherited configurations if the job uses **extends** or templates.
3. **Check UI sources.** Open the project's Settings > CI/CD > Variables. If the variable is missing or you need to check group values, inspect Settings > CI/CD > Variables of the parent group and subgroups; for Self-Managed, an administrator can check instance variables.
4. **Check pipeline creation inputs.** Inspect schedules, Run pipeline actions, APIs, triggers, push options, and upstream pipelines to see if they passed the same variable name. For manual jobs, check variables entered when triggering.
5. **Check dotenv and job relationships.** Inspect the report artifact of the dotenv producer job and verify the current job has appropriate **needs** or **dependencies**.
6. **Apply precedence order.** Eliminate sources that do not apply due to scope or permissions, then pick the remaining source with the highest precedence.
7. **Verify the value safely in the job environment.** Only print non-sensitive configuration variables. For secrets, check whether the variable is provided without printing its contents.

A quick checklist:

| Question | Where to check |
|---|---|
| Is the variable name spelled with different casing? | YAML, Settings, and scripts |
| Was a value entered when running the pipeline or manual job? | Pipeline page, schedule, API, or trigger |
| Is there a variable with the same name at project/group/instance level? | Settings > CI/CD > Variables |
| Does the variable come from dotenv? | Report-producing job, `needs`, and `dependencies` |
| Which rule matched and which `rules:variables` did it set? | Job `rules` and `workflow:rules` |
| Do protected settings or environment scope allow the variable to appear? | Variable config, protected refs, and job environment |
| Does the value come from an external secret or input? | `secrets` configuration or `spec:inputs` declaration |

## 9. Debugging without leaking secrets

For non-sensitive variables such as **DEPLOY_TARGET**, you can print the value to confirm:

~~~yaml
inspect_deploy_target:
  stage: test
  script:
    - printf 'DEPLOY_TARGET=%s\n' "$DEPLOY_TARGET"
    - printf 'PIPELINE_SOURCE=%s\n' "$CI_PIPELINE_SOURCE"
    - printf 'COMMIT_REF=%s\n' "$CI_COMMIT_REF_NAME"
~~~

For secrets, check only for presence:

~~~yaml
check_deploy_credentials:
  stage: test
  script:
    - |
      if [ -n "$DEPLOY_TOKEN" ]; then
        echo "DEPLOY_TOKEN is available"
      else
        echo "DEPLOY_TOKEN is missing"
        exit 1
      fi
~~~

Do not use **env**, **printenv**, **set -x**, or **echo "$DEPLOY_TOKEN"** to diagnose issues. Masking hides values in logs under certain conditions, but does not prevent malicious code from reading a variable and exfiltrating it. Anyone with permission to edit **.gitlab-ci.yml** or executed scripts can expose both masked and protected variables if the pipeline is granted access to them. Review pipeline changes and restrict which Runners, branches, and environments can access secrets.

If a variable is of type **File**, the environment variable contains the path to a temporary file, not the file contents. When a tool needs a file, pass the path from that variable to the tool; do not print the file contents to logs.

## 10. Common errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| YAML specifies staging but job receives production | Project or a higher-precedence source sets the same name. | Check pipeline variables, project, group, and instance in order. |
| Job receives different values across branches | Different `rules:variables`, protected variables, or scope conditions apply. | Identify the matching rule, branch/tag, and protected status. |
| Variable exists in Settings but job reports it empty | Environment scope does not match, protected variable is not provided, or fork pipeline lacks access to parent variables. | Check environment, protected refs, and pipeline source. |
| Dotenv generates a new value but job keeps old value | A project, group, instance, or pipeline variable has higher precedence than dotenv. | Look for duplicate variable names in higher-precedence sources. |
| Manual job uses a value not in YAML | The user triggering the job entered a variable for the manual job. | Check variables entered when running the manual job. |
| File variable cannot be used as a string value | Environment value is a temporary file path. | Read the file via the path in the variable and pass the path to the tool. |
| Values with leading zeros get changed | YAML parses unquoted values as numbers according to YAML rules. | Quote string values, e.g., `BUILD_CODE: "00125"`. |
| Secret does not appear in merge request pipeline | Protected variable or fork/MR policy disallows access. | Check permissions, protected refs, and security policies before changing scope. |

When behavior needs to change, prefer removing unnecessary duplicate declarations or renaming variables so each source has a clear responsibility. Avoid resolving every conflict by raising a variable's precedence; doing so can cause another job to receive an unexpected value.

## 11. Practice exercise

Create a test project and follow these steps:

1. Set **DEPLOY_TARGET: "staging"** at the top level in **.gitlab-ci.yml**.
2. Create a variable with the same name at the project level with value **production**, then run the pipeline and record the result.
3. Run the pipeline manually and pass **DEPLOY_TARGET=canary**; compare the value against the previous two sources.
4. Remove the pipeline variable, add a variable with the same name at the group level and then project level to observe which wins. If you have a subgroup, set another value in the subgroup closest to the project.
5. Create a dotenv report containing **BUILD_VERSION**, pass it via **needs**, and try declaring the same name at the project level to confirm precedence.
6. Create a variable with environment scope **production**, then run a job with a different environment and observe whether the variable is available.
7. Create a test secret, check only its presence/absence in the log, and verify the secret content is not printed.

After each run, note which highest-precedence source is taking effect and explain why lower-precedence sources did not determine the final value.

## 12. Self-check

- [ ] I can describe the precedence order from policy variables down to predefined variables.
- [ ] I can distinguish pipeline variables, project, group, instance, and dotenv variables.
- [ ] I understand the order within YAML: `rules:variables`, job variables, `workflow:rules:variables`, then top-level variables.
- [ ] I know that the subgroup closest to the project wins when group variable names collide.
- [ ] I check protected status, environment scope, and pipeline source before concluding a variable is missing.
- [ ] I distinguish CI/CD variables from inputs and external secrets.
- [ ] I know how to trace a variable across YAML, Settings, pipeline inputs, dotenv, and manual jobs.
- [ ] I can diagnose secrets without printing values or the entire environment to logs.

## References

- [GitLab Docs: CI/CD variables and precedence](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab Docs: Dotenv variables](https://docs.gitlab.com/ci/variables/dotenv_variables/)
- [GitLab Docs: CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
- [GitLab Docs: External secrets](https://docs.gitlab.com/ci/secrets/)
