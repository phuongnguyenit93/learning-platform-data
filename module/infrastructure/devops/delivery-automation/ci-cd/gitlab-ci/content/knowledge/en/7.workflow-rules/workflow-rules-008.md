# when, allow_failure, and Variables Set per Rule

This lesson belongs to the **workflow and rules** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides learners through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also practice managing artifacts, caching, secrets, merge requests, and release environments to automate safe software delivery.

In GitLab CI/CD, rules do more than decide whether a job appears in a pipeline. The first matching rule can also set when the job runs using when, control the impact of failures using allow_failure, and supply job-specific variables using variables. Understanding how these attributes work together helps you build optional test jobs, approval-gated deployment steps, and configurations tailored by branch or pipeline source.

After this lesson, you will be able to:

- Explain rule evaluation order and the principle that only the first matching rule applies.
- Choose a when value suited to the pipeline conditions and state.
- Distinguish an optional manual job from a pipeline-blocking manual job.
- Set allow_failure at the job level or per rule and predict its impact on pipeline status.
- Set per-rule variables to select environments, strategies, or job execution parameters.

## 1. The First Matching Rule Determines Job Attributes

GitLab evaluates entries in rules in order from top to bottom. The first entry whose conditions match determines whether the job is added to the pipeline and which attributes are applied. GitLab stops evaluating after the first match; rules below it are not merged with that rule.

A rule can contain multiple conditions such as if, changes, or exists. When a rule has multiple conditions, all conditions in the rule must be true for the rule to match. Once matched, attributes such as when, allow_failure, and variables from that rule itself are applied.

~~~yaml
run_checks:
  stage: test
  script:
    - ./run-checks.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
      when: on_success
      variables:
        CHECK_SCOPE: "push"
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: on_success
      variables:
        CHECK_SCOPE: "full"
    - when: never
~~~

In the example:

- If the pipeline is created by a push, the first rule matches. The job runs with on_success and receives CHECK_SCOPE=push.
- If the pipeline is not a push but runs on the default branch, the second rule matches. The job receives CHECK_SCOPE=full.
- If none of the rules above match, the final rule with when: never excludes the job from the pipeline.

Because the first match stops evaluation, if a push pipeline runs on the default branch both conditions are true, yet the job still uses CHECK_SCOPE=push. If you want the default branch case to take priority, reorder the rules.

~~~mermaid
flowchart TD
    A[Start evaluating rules] --> B{Does Rule 1 match?}
    B -->|Yes| C[Apply when, allow_failure, variables from Rule 1]
    B -->|No| D{Does Rule 2 match?}
    D -->|Yes| E[Apply attributes from Rule 2]
    D -->|No| F{Does next rule match?}
    F -->|Yes| G[Apply attributes from that rule]
    F -->|No| H[Do not add job if no rule matches]
~~~

Do not split rules with the same intent across multiple entries expecting GitLab to combine when from one rule with variables from another. Place the required attributes alongside the matching rule's conditions.

## 2. when Decides When and Under What Conditions a Job Runs

when describes when GitLab allows a job to start in the pipeline flow. If unspecified, jobs typically use on_success.

In rules:when, commonly used values are:

| Value | Behavior |
|---|---|
| on_success | Runs when required prior jobs complete successfully. This is the default if no other when is set. |
| on_failure | Runs when a prior job fails in a way that moves the pipeline into a failure-handling path. |
| always | Runs regardless of the success or failure status of prior jobs, provided dependency conditions and pipeline configuration allow it. |
| manual | Waits for an authorized user to trigger the job. |
| never | Does not add the job to the pipeline when this rule matches. |

when can be placed at the job level or inside individual rules. If a matching rule sets when, that value takes precedence. If the matching rule does not set when, GitLab uses the job-level when if present; otherwise it defaults to on_success.

~~~yaml
deploy:
  stage: deploy
  when: on_success
  script:
    - ./deploy.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
    - when: never
~~~

Here, when: manual in the rule matching the default branch overrides when: on_success at the job level. Other branches match the never rule, so the job does not appear.

### Distinguishing on_failure and always

on_failure fits tasks that handle pipeline failures, such as sending notifications or collecting investigation data. always fits steps that need to run after both success and failure, such as saving diagnostic data or performing controlled cleanup.

~~~yaml
notify_failure:
  stage: report
  script:
    - ./notify-failure.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
      when: on_failure

collect_diagnostics:
  stage: report
  script:
    - ./collect-diagnostics.sh
  rules:
    - when: always
~~~

Note: a failed job marked allow_failure: true does not transition the pipeline to a failed state. Therefore, an on_failure job is not triggered solely because such an optional job has a failed status. Distinguish real errors that fail the pipeline from allowed failures.

always also does not mean a job bypasses all dependency relationships. If a job declares needs, it still must satisfy those wait dependencies. In addition, a job might not run if canceled or if the pipeline cannot continue due to other operational conditions.

## 3. allow_failure Decides Whether Errors Fail the Pipeline

allow_failure tells GitLab whether a job failure is allowed without failing the pipeline:

- allow_failure: false: job failure fails the pipeline in the normal flow.
- allow_failure: true: the pipeline can continue even if the job fails; GitLab typically displays the job with a warning or allowed-failure status.

~~~yaml
optional_quality_check:
  stage: test
  script:
    - ./experimental-check.sh
  allow_failure: true
~~~

The job above can fail while the pipeline continues. This is useful when piloting a new check or running an extra tool that is not yet a release gate. For mandatory checks such as unit tests or security checks that must block a release, keep allow_failure: false.

allow_failure can be declared at the job level or per rule. When declared inside the matching rule, the rule's value takes precedence over the job-level value. If the rule omits it, GitLab uses the job-level value or the corresponding default.

~~~yaml
security_scan:
  stage: test
  script:
    - ./security-scan.sh
  allow_failure: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      allow_failure: false
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      allow_failure: true
    - when: never
~~~

In the example, the job allows failure at the job level. However, when running on the default branch, the first rule sets allow_failure: false, so a scan error fails the pipeline. For merge requests not hitting the first rule, the second rule lets the job fail while the pipeline continues.

### Manual Jobs and the Default Value of allow_failure

This is an important distinction to remember:

| How manual is declared | Default value of allow_failure | Meaning |
|---|---:|---|
| when: manual at job level, outside rules | true | Optional manual job; the pipeline can proceed without running the job. |
| when: manual inside a rule | false | Blocking manual job; the pipeline waits until the job is run or handled according to its state. |

Because the defaults differ, declare allow_failure explicitly when using when: manual inside a rule.

~~~yaml
optional_preview:
  stage: deploy
  script:
    - ./deploy-preview.sh
  rules:
    - if: '$CI_COMMIT_BRANCH =~ /^feature\/.+$/'
      when: manual
      allow_failure: true

production_release:
  stage: deploy
  script:
    - ./deploy-production.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
~~~

optional_preview is an optional step: users can run it when needed, but the pipeline does not have to wait for it to be considered complete. production_release is a mandatory manual approval step: the pipeline waits for an authorized user to trigger the job; subsequent steps in the flow are also blocked until the job is handled.

Do not conclude whether a pipeline is blocked just by looking at the manual label. Check allow_failure in the matching rule or the value inherited from the job level.

## 4. Setting Per-Rule Variables with rules:variables

When a job needs to run with different parameters per branch, tag, or pipeline source, you can set variables directly in a rule. Only variables belonging to the first matching rule are applied to the job.

~~~yaml
deploy:
  stage: deploy
  variables:
    DEPLOY_ENV: "staging"
    DEPLOY_METHOD: "rolling"
  script:
    - ./deploy.sh --environment "$DEPLOY_ENV" --method "$DEPLOY_METHOD"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
      variables:
        DEPLOY_ENV: "production"
        DEPLOY_METHOD: "blue-green"
    - if: '$CI_COMMIT_BRANCH == "develop"'
      variables:
        DEPLOY_ENV: "staging"
        DEPLOY_METHOD: "rolling"
    - if: '$CI_COMMIT_BRANCH =~ /^release\/.+$/'
      variables:
        DEPLOY_ENV: "preproduction"
        DEPLOY_METHOD: "canary"
    - when: never
~~~

The job has two default variables at the job level. When the branch is the default branch, the first rule matches and overrides both variables with the production configuration. This rule also sets the job to mandatory manual. When the branch is develop or a matching release branch, the corresponding rules select different environments and deployment methods. Branches outside these cases do not get the deploy job.

Variables in a rule are added to the job's environment. If the same variable name is declared at the job level and in the matching rule, the value in the rule takes precedence. These variables are scoped to the created job; they do not automatically become shared variables for every job in the pipeline.

### Per-Rule Variables Are Not for Storing Secrets

rules:variables is suited for non-sensitive configuration values such as environment names, test modes, deployment regions, or feature flags. Do not place tokens, passwords, private keys, or credentials in YAML because repository contents can be read by users with repository access.

For secrets, use protected or masked CI/CD variables or a secrets provider per system policy. Variables passed from the pipeline or higher-precedence sources can override certain job-declared values; therefore, do not rely on rules:variables as the sole mechanism to lock down a production environment. Combine ref controls, protected environments, deployment permissions, and appropriate approvals.

## 5. Combining when, allow_failure, and variables

All three attributes can appear together in a single rule. Each answers a different question:

| Attribute | Question | Effect |
|---|---|---|
| when | When does the job run, or what action does it require? | Selects execution condition, waits for manual action, or excludes the job from the pipeline. |
| allow_failure | If the job fails, how does the pipeline react? | Allows the pipeline to continue or marks the pipeline as failed. |
| variables | Which configuration should the job run with? | Supplies job-specific environment variables according to the matching rule. |

The following example combines all three attributes for a deployment workflow:

~~~yaml
deploy_app:
  stage: deploy
  script:
    - ./deploy.sh "$DEPLOY_ENV" "$CI_COMMIT_SHORT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
      variables:
        DEPLOY_ENV: "production"
    - if: '$CI_COMMIT_BRANCH == "develop"'
      when: on_success
      allow_failure: false
      variables:
        DEPLOY_ENV: "staging"
    - when: never
~~~

On the default branch, the job appears as manual and blocks the pipeline until executed. The script receives DEPLOY_ENV=production and reads the commit SHA directly from the CI_COMMIT_SHORT_SHA variable available in the job environment. On develop, the job runs automatically when preceding steps succeed and receives DEPLOY_ENV=staging. Remaining branches have no deploy job. This keeps per-rule variables simple while avoiding dependence on whether one rule-set variable references another variable.

## 6. Common Configuration Mistakes

| Configuration or symptom | Why does it happen? | Resolution |
|---|---|---|
| Specific rule appears after general rule. | General rule matches first and GitLab stops evaluating. | Place specific rules before broad ones; keep a fallback when: never at the end if needed. |
| Manual job unexpectedly blocks the pipeline. | when: manual in a rule defaults to allow_failure: false. | Set allow_failure: true if the job is genuinely optional. |
| Manual job does not block pipeline despite being a release step. | Manual jobs outside rules default to allow_failure: true, or the rule set true. | Explicitly set allow_failure: false for steps requiring approval. |
| Job fails yet pipeline succeeds. | Job has allow_failure: true at the job level or in the matching rule. | Check both locations and the value in the matching rule. |
| Job receives the wrong environment. | Another rule matched first, or the rule's variables did not apply because the condition was wrong. | Inspect rule order and check variable values in job logs without printing secrets. |
| Job uses default variable instead of per-rule variable. | Rule did not match, or the variable was not inside the matching rule. | Check the conditions and where variables are declared. |
| Failure-notification job does not run after a failed job. | Source job is marked allow_failure: true, so its error does not send the pipeline into the on_failure branch. | Check the allow_failure status of the source job. |
| Job does not appear. | No rule matched or the matching rule set when: never. | Cross-check CI_PIPELINE_SOURCE, branch, tag, changes, and variables used in conditions. |

When inspecting, open the pipeline and identify which rule is likely to match based on source, branch, or tag. Then read when, allow_failure, and variables right inside that rule. Do not look only at job-level values because attributes in the matching rule can override them.

## 7. Workflow for Designing Multi-Mode Job Rules

When a job behaves differently across environments or pipeline types, follow this sequence:

1. **Identify cases:** list the branches, tags, merge requests, or pipeline sources to support.
2. **Order by priority:** place specific cases before general cases because GitLab uses the first matching rule.
3. **Choose when:** decide whether the job runs automatically, only on failure, always, waits for manual trigger, or is excluded from the pipeline.
4. **Choose allow_failure:** decide whether errors are permitted or must block the pipeline. For manual jobs inside rules, write the value explicitly to avoid confusion over defaults.
5. **Set per-rule variables:** declare rules:variables for environments or execution modes; keep secrets in a secret management system.
6. **Add a fallback:** use a final when: never rule if the job should appear only in the listed cases.
7. **Test the pipeline:** use CI Lint to verify syntax, then trigger pipelines on representative branches/refs and inspect jobs, manual states, variables, and failure outcomes.

Test at least one case per rule, one case that matches no rule, and one case where multiple conditions are true at the same time. This testing approach helps uncover general rules shadowing specific ones or misselected environment variables.

## 8. Self-Check

**Scenario 1:** Two rules could both match the current pipeline. Does GitLab apply attributes from both or only one?

Answer: only the first matching rule. GitLab stops evaluating once it finds the first rule that satisfies its conditions.

**Scenario 2:** A job has when: manual in a rule without declaring allow_failure. Is the job optional by default?

Answer: no. Manual jobs created via rules:when default to allow_failure: false, so they typically block the pipeline until run. Set allow_failure: true if you want the job to be optional.

**Scenario 3:** A job has allow_failure: true at the job level, but the matching rule sets allow_failure: false. If the job fails, does the pipeline fail?

Answer: yes. The value in the matching rule takes precedence and a job error fails the pipeline.

**Scenario 4:** A job defines DEPLOY_ENV=staging at the job level. The matching rule declares DEPLOY_ENV=production. Which value does the script receive?

Answer: production. Variables in the matching rule override variables of the same name at the job level.

**Scenario 5:** An on_failure job does not run even though an earlier test job shows as failed. What is one possibility to check?

Answer: the test job may have allow_failure: true set. In that case the failure is allowed and does not transition the pipeline to the failed branch to trigger on_failure jobs.

**Scenario 6:** You want a production deployment job to require user approval, and a deployment failure must fail the pipeline. What should be declared in the rule?

Answer: set when: manual and allow_failure: false, and restrict the rule to the refs or conditions authorized for production deployment.

Placing when, allow_failure, and variables alongside each rule's conditions makes the configuration clear: when the job runs, how failures affect the pipeline, and which environment is used. This is the foundation for controlling GitLab CI/CD pipelines across branches, merge requests, and approval-gated release workflows.
