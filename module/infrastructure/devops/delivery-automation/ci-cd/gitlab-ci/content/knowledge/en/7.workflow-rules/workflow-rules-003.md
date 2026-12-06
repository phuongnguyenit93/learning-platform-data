# Evaluation Order and First-Match Rules

GitLab CI/CD uses **workflow:rules** to decide whether a pipeline is created and uses **rules** in each job to decide whether that job is included in the pipeline. Both evaluate their lists of conditions in order from top to bottom. When GitLab encounters the first matching rule, it applies that rule's result and stops evaluating the list.

This rule directly affects whether pipelines run for pushes, merge requests, tags, or schedules. If you place a broad condition above a specific condition, the broad rule can match first and prevent the rules below it from ever being evaluated. This lesson helps you read evaluation order, design conditions intentionally, and verify cases where pipelines or jobs are created or excluded.

## 1. Two Decision Levels: Pipeline and Job

Pipeline creation has two levels:

1. GitLab evaluates **workflow:rules** first. If no rule allows creating the pipeline, the pipeline is not created and there are no jobs left to evaluate.
2. If the pipeline is allowed to be created, GitLab evaluates each job's **rules**. Each job has its own rule list; the job is added to or excluded from the pipeline depending on its first match.

| Configuration | Question decided | Scope |
|---|---|---|
| workflow:rules | Should a pipeline be created for this event? | Entire pipeline |
| job rules | Should this specific job appear in the pipeline, and under what conditions does it run? | One job |

workflow:rules cannot force a job to appear if the job's own rules exclude it. Likewise, a job's rules cannot create a pipeline when workflow:rules has already rejected the event. Therefore, define the accepted pipeline sources first, then design conditions for each job.

## 2. How GitLab Evaluates a Rules List

GitLab reads rules in the order they are declared. Each rule can contain one or more conditions such as if, changes, and exists. When a rule has multiple conditions, every condition in that rule must be true for the rule to match. In other words:

- Conditions within the same rule are combined with **AND**.
- Different rules are evaluated sequentially; the first matching rule determines the outcome.
- If the matching rule specifies when, allow_failure, variables, or other supported attributes, GitLab applies those values to the job.
- If no rule matches, the job is not added to the pipeline.

For example, both if and changes conditions in the same rule must be true:

~~~yaml
run_frontend_tests:
  stage: test
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "frontend/**/*"
          - "package-lock.json"
~~~

The job is added to a merge request pipeline only when changes touch the declared paths. If the pipeline is not a merge request or none of the paths match, this rule does not match and the job is excluded because there are no further rules.

Conversely, multiple rules are ordered alternatives. Example:

~~~yaml
deploy_preview:
  script:
    - ./scripts/deploy-preview.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: never
    - if: '$CI_COMMIT_BRANCH'
      when: on_success
~~~

For the main branch, the first rule matches and the job is excluded. GitLab does not skip the when: never rule to try the second rule. For any other branch, the first rule does not match, the second rule matches, and the job is added to the pipeline.

## 3. Meaning of the First Matching Rule

The when attribute describes how a job is executed when a rule matches. Some common values:

| when | Meaning in a job |
|---|---|
| on_success | Runs when required prior jobs succeed. This is the typical default. |
| manual | Creates a job waiting for a user to trigger it manually. |
| always | Runs regardless of the success or failure status of prior jobs, subject to dependency relationships. |
| on_failure | Runs when a required prior job fails. |
| never | Does not add the job to the pipeline if this rule is the first match. |
| delayed | Delays the job for a duration configured by start_in. |

For **workflow:rules**, when only uses always or never: always allows pipeline creation and never rejects pipeline creation. Do not use manual, delayed, on_success, or on_failure in workflow rules.

allow_failure can also be set inside a job rule. Declare it explicitly when using a manual job so readers know whether the pipeline is considered failed if that job does not run or fails:

~~~yaml
review_deployment:
  script:
    - ./scripts/deploy-review.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: manual
      allow_failure: true
    - when: never
~~~

In this example, the manual job appears only in merge request pipelines. The final rule excludes the job from all remaining cases. allow_failure: true ensures that failing or not running the manual job does not block the pipeline the way a required job would.

## 4. Distinguishing Workflow Order from Job Rules Order

Consider the following condensed configuration:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == "main"'
    - when: never

stages:
  - test
  - deploy

test:
  stage: test
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == "main"'
    - when: never

deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
      allow_failure: false
    - when: never
~~~

For a merge request, the first workflow rule matches, so the pipeline is created. The test job also matches its first rule and is added. The deploy job does not match the main branch rule; its final rule matches and excludes the job.

For a push to main, the first workflow rule does not match, the second matches, so the pipeline is created. The test job matches its second rule. The deploy job matches its first rule and appears as manual, requiring user activation. No other jobs exist in this example.

For a push to another branch, neither of the first two workflow rules matches, so the final when: never rule rejects the pipeline. No jobs are created. This shows that job rules are evaluated only after workflow allows the pipeline.

## 5. Ordering Specific Rules Before General Rules

A common mistake is placing a general rule above an exception rule:

~~~yaml
test:
  script:
    - npm test
  rules:
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
~~~

The first condition is true for every named branch, including main. Consequently, the second rule is never evaluated; the job on main runs with the default on_success instead of waiting for manual action.

Change the order:

~~~yaml
test:
  script:
    - npm test
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
      allow_failure: false
    - if: '$CI_COMMIT_BRANCH'
      when: on_success
    - when: never
~~~

Now the main branch matches the first rule and requires manual action. Other branches match the second rule and run automatically. Cases without a branch, such as tag pipelines, do not match the first two rules and are excluded by the final rule.

A useful principle is to place narrow exceptions first, specific conditions next, and broad catch-all conditions at the end. If you want to reject a case, place the when: never rule for that case before any general rule that could allow execution.

## 6. Combining if, changes, and exists

Three common conditions help scope a job by pipeline source and repository contents:

- **if** checks predefined or custom variables using an expression. For example: CI_PIPELINE_SOURCE == "push", CI_COMMIT_BRANCH == "main", or two conditions combined with &&.
- **changes** checks whether paths have changed within the pipeline's comparison scope. You can use paths to list files or path patterns.
- **exists** checks whether declared paths exist in the repository at the ref being evaluated.

Example of a Docker validation job that appears only when a merge request pipeline has relevant changes and the repository contains a Dockerfile:

~~~yaml
docker_validation:
  stage: test
  script:
    - docker build -t app:test .
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "Dockerfile"
          - "docker/**/*"
      exists:
        - "Dockerfile"
    - when: never
~~~

The first rule requires all three conditions simultaneously: the source is a merge request, one of the paths changed, and Dockerfile exists. If any condition is missing, the rule does not match and the final rule excludes the job.

Note on rules:changes: in a merge request pipeline, GitLab compares changes against the target branch; in a push pipeline, GitLab compares against the previous commit. For some pipeline sources without a push event to compare against, changes may evaluate to true. If you need to compare against a fixed ref, consider using compare_to and verify the result with CI Lint and test pipelines.

## 7. Controlling Pipeline Sources with workflow:rules

A repository can create pipelines from multiple events: push, merge request, tag, schedule, web, or API. If workflow is not designed explicitly, a push to a branch with an open merge request can create both a branch pipeline and a merge request pipeline.

The following example allows only merge requests, schedules, branch pushes, or tags. When a branch already has an open merge request, the branch pipeline from a push event is rejected to avoid duplicating the merge request pipeline:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
~~~

Order is crucial:

1. Merge requests are allowed immediately in the first rule.
2. Schedules are allowed in the second rule.
3. Pushes to a branch with an open merge request match the rejection rule.
4. Pushes to a branch without a merge request match the rule allowing branch pipelines.
5. Tag pushes match the rule allowing tag pipelines.
6. All other sources are rejected by the final rule.

The branch pipeline rejection rule must come after the merge request rule. Placing a branch-with-merge-request condition first could block certain contexts unintentionally. The example also explicitly restricts accepted sources; if the project needs pipelines from web, API, or triggers, add rules for those sources before the final when: never rule.

## 8. Case Verification Table

With the workflow from the previous section, you can predict the outcomes as follows:

| Event | Relevant condition | Workflow outcome |
|---|---|---|
| Create or update a merge request | CI_PIPELINE_SOURCE is merge_request_event | Pipeline allowed at the first rule |
| Run a scheduled pipeline | CI_PIPELINE_SOURCE is schedule | Pipeline allowed at the second rule |
| Push to a branch with an open merge request | Branch and CI_OPEN_MERGE_REQUESTS both have values | Branch pipeline rejected at the third rule |
| Push to a branch without an open merge request | Branch present, CI_OPEN_MERGE_REQUESTS empty | Allowed at the fourth rule |
| Push a tag | CI_COMMIT_TAG present, no branch | Allowed at the fifth rule |
| Run pipeline from UI or API | Source is web or api | No allow rule matches, so rejected |

Variables such as CI_PIPELINE_SOURCE, CI_COMMIT_BRANCH, CI_COMMIT_TAG, CI_OPEN_MERGE_REQUESTS, and CI_DEFAULT_BRANCH help distinguish contexts. Not every variable has a value in every pipeline type: for example, a tag pipeline has no CI_COMMIT_BRANCH, while a merge request pipeline uses the merge_request_event source. Check variables appropriate to the pipeline type rather than assuming every variable exists.

## 9. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Pipeline is not created | No workflow rule matches or a when: never rule matches before an allow rule. | Check pipeline source, variables, and rule order; add rules for sources that need support. |
| Job does not appear even though pipeline ran | No job rule matches or the first matching rule excludes the job. | Inspect each job condition and the first matching result. |
| Job runs automatically when manual was expected | A general rule matched before the manual rule. | Move the specific manual condition above the general condition. |
| Push creates two pipelines for the same commit | Workflow allows both branch pipelines and merge request pipelines. | Design workflow by source and handle branches with open merge requests. |
| Job runs when no relevant file changed | changes is used in a pipeline source with unexpected diff rules or missing compare_to. | Check pipeline source and specify an explicit comparison ref when needed. |
| Job is skipped even though one condition is true | Other conditions in the same rule are false. | Remember that if, changes, and exists within one rule must all match. |

Do not mix only/except with rules in the same pipeline design without a clear reason. The two mechanisms evaluate differently and can make it hard for readers to predict which jobs are created. Prefer standardizing on rules so conditions stay together and evaluation order is easy to inspect.

## 10. Configuration Checks and Practice

Before pushing changes to workflow or job rules, use CI Lint in GitLab to verify syntax and structure. Then test each context with its corresponding pipeline: merge request, branch push, tag push, and schedule. Compare the list of pipelines, created jobs, excluded jobs, and manual attributes.

Practice with a test repository:

1. Write a workflow that allows merge requests and branch pushes, then add a rule rejecting branch pipelines when the branch already has an open merge request.
2. Create a test job that runs only for merge requests when src/ or test/ changes.
3. Create a manual deploy job only for protected tags.
4. Intentionally place a general rule at the top, observe the result, then move the specific rule first to compare.
5. Add a new pipeline source such as schedule or API and determine where to place the rule to allow that source.

When evaluating results, answer three questions: is the pipeline created, which jobs are added to the pipeline, and which first matching rule determines each job's behavior? If you can answer these three questions, you can predict and debug most issues related to the ordering of workflow:rules and rules.

## 11. Self-Check

- [ ] I can distinguish between pipeline-creation decisions in workflow:rules and job-inclusion decisions in rules.
- [ ] I understand that GitLab stops at the first matching rule.
- [ ] I know that conditions within the same rule are combined with AND.
- [ ] I know that when: never is the outcome of a matching rule, not an instruction to try the next rule.
- [ ] I order specific conditions before general conditions.
- [ ] I know how to use if, changes, and exists within the same rule.
- [ ] I have verified the supported pipeline sources with CI Lint and test pipelines.
