# Distinguishing CI, Continuous Delivery, and Continuous Deployment in GitLab

This lesson belongs to module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. The module guides learners through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caching, secrets, merge requests, and release environments to automate a safe software delivery workflow.

After this lesson, you will be able to explain the three concepts—CI, continuous delivery, and continuous deployment—identify them in a GitLab pipeline, and choose how to control the production release step to match your project's confidence level.

## 1. Three Concepts Describing Three Levels of Automation

CI stands for *Continuous Integration*. Continuous delivery and continuous deployment are both commonly abbreviated as CD. Therefore, when discussing CD, it is important to clarify whether you mean delivery or deployment.

### Continuous Integration

Continuous integration is the practice of integrating source code changes into a shared branch frequently, then automatically verifying them to detect integration issues early. Every commit push or merge request creation/update can trigger a pipeline.

A CI pipeline typically performs tasks such as:

- Installing dependencies and checking formatting or coding rules.
- Compiling or building the application.
- Running unit tests, integration tests, and appropriate quality checks.
- Returning results to the commit or merge request so the team detects errors before merging.

The goal of CI is to keep the integration branch in a buildable and testable state while shortening feedback time when a change introduces errors. CI does not by itself require the application to be deployed to production. A project can practice CI well even if all deployment steps are still carried out separately.

### Continuous Delivery

Continuous delivery extends CI by automating the steps that bring verified changes into a releasable state. A pipeline can build a software package, store artifacts, deploy to a test or staging environment, and run smoke tests and post-deployment checks.

When the pipeline completes, the new version is ready to be released to production. The organization may still require an authorized person to click the deploy button, approve the change, or pick a release window. The core idea is that preparing and verifying the release is automated, while the decision to deliver it to users may remain under human control.

For example: every merge request runs tests; after changes are merged into the default branch, GitLab builds an artifact and automatically deploys that artifact to staging. The release team verifies the results and then triggers the production deployment job. This is a continuous delivery workflow.

### Continuous Deployment

Continuous deployment goes one step further: every change that passes the entire pipeline and release conditions is automatically deployed to production. There is no manual approval step for each individual deployment.

This requires sufficiently reliable automated testing and strong production observability. The team needs post-deployment health checks, monitoring of errors and latency, rollback or roll-forward mechanisms, and ways to limit release blast radius such as canary deployments or feature flags. Without these safeguards, automatically pushing every change to production can increase operational risk.

Automatically deploying to staging is not continuous deployment. The term refers to automatically deploying to production after changes satisfy defined conditions.

### Quick Comparison

| Aspect | Continuous Integration | Continuous Delivery | Continuous Deployment |
| --- | --- | --- | --- |
| Focus | Integrate and verify changes frequently | Keep versions continuously ready to release | Automatically deliver qualifying versions to production |
| Build and test | Automated | Automated | Automated |
| Artifact packaging | Optional | Part of the release flow | Part of the release flow |
| Staging deployment | Not required | Typically automated | Typically automated |
| Production deployment | Not implied | May require manual action/approval | Automated once pipeline and policy allow |
| Human role | Review and merge changes | May decide when to release | No manual approval per individual deployment |

## 2. How Does GitLab CI/CD Express These Levels?

GitLab CI/CD provides the mechanism to execute pipelines defined in `.gitlab-ci.yml`. A pipeline is a collection of jobs; each job contains commands to execute and is run by GitLab Runner. Jobs are usually grouped into stages to represent the overall order of the workflow.

Several components commonly used when designing pipelines:

| Component | Role in the Pipeline |
| --- | --- |
| `workflow: rules` | Determines when GitLab creates a pipeline, such as for merge requests or the default branch. |
| `stages` | Declares phases such as verification, packaging, and deployment. Stages run in declared order; jobs within the same stage can run in parallel. |
| `job` and `script` | Defines the task and commands that the Runner must execute. |
| `rules` | Determines whether a job is included in the pipeline and under what conditions it runs. |
| `needs` | Declares dependencies so a job can start once required jobs complete, even without waiting for the entire previous stage. |
| `artifacts` | Stores build outputs or reports for downstream jobs to use and for the team to retrieve. |
| `environment` | Associates a deployment job with an environment like `staging` or `production`, helping track deployments. |
| `when: manual` | Creates a job requiring manual user triggering, often used as a release gate. |

These components do not by themselves dictate whether a project is practicing CI, delivery, or deployment. How the pipeline combines them creates the corresponding workflow. For instance, test jobs on merge requests represent CI; automated staging deployment with production waiting for approval represents continuous delivery; automated production deployment after all checks pass represents continuous deployment.

## 3. Example: Continuous Delivery Pipeline with a Manual Production Gate

> The example below illustrates a Node.js application. Deployment commands and tools inside the image must be adapted to the project's actual infrastructure.

```yaml
stages:
  - verify
  - package
  - deploy

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

unit_tests:
  stage: verify
  image: node:22
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

build_package:
  stage: package
  image: node:22
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 30 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_staging:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build_package
      artifacts: true
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
    url: https://staging.example.invalid
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build_package
      artifacts: true
    - job: deploy_staging
      artifacts: false
  script:
    - ./scripts/deploy.sh production
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Execution flow of the example:

1. When a merge request is present, GitLab creates a pipeline and runs `unit_tests`. The pipeline provides early feedback if tests fail.
2. When a commit is merged into the default branch, the pipeline re-runs tests, then `build_package` creates the `dist/` directory and stores it as an artifact.
3. `deploy_staging` receives the artifact from the build job and deploys to the staging environment. The team can add smoke tests or acceptance checks right after this step.
4. `deploy_production` appears only as a manual job on the default branch. `allow_failure: false` turns the manual job into a blocking gate for the pipeline until it is triggered and completes. `resource_group: production` prevents multiple jobs from deploying to the same production environment simultaneously.

This is continuous delivery: building, testing, and staging deployment are automated; production already has a ready release job but still requires an authorized person to trigger it. `environment` helps GitLab record deployment targets. In real projects, configure protected environments, deployment permissions, and protected CI/CD variables to restrict who can release.

The artifact is built once and promoted through deployment steps. This practice ensures staging and production receive the exact same verified version. Avoid rebuilding a different package when clicking production deploy, because the newly built package might differ from the one verified in staging.

## 4. Transitioning from Continuous Delivery to Continuous Deployment

If a project already has reliable automated tests, post-deployment checks, monitoring, and an appropriate recovery plan, the team can automate the production job. In the example above, replace `when: manual` with `when: on_success`:

```yaml
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: on_success
```

Then, once `build_package` and `deploy_staging` complete successfully, GitLab automatically runs `deploy_production` without requiring a user to click a button. This is continuous deployment provided there is no other manual approval step for each release and the job genuinely deploys to production.

Changing `when` is not sufficient to ensure safe deployment. Before enabling automated production deployment, verify at least the following points:

- Tests cover critical business flows; the pipeline includes appropriate security and quality checks.
- Artifacts are traceable to a commit or version, retained long enough, and promoted consistently across environments.
- Secrets and deployment credentials are managed via CI/CD variables or a secret manager with proper scope and permissions.
- The deployment job includes health checks or smoke tests; the team monitors errors, latency, and operational metrics post-release.
- A tested rollback or roll-forward plan exists; blast radius can be limited using canary releases or feature flags.
- Production environment permissions and policies match an automated release model. A workflow that still requires manual approval for every deployment remains delivery with an approval gate.

## 5. How to Identify the Workflow in a Project

When reading `.gitlab-ci.yml` or inspecting pipelines in GitLab, trace a change from merge request to production and answer three questions:

1. Is every change automatically built and tested? If yes, the project is practicing the core of CI.
2. After tests pass, is the version packaged and brought to a releasable state? If yes, the project is progressing to continuous delivery.
3. Does the production deployment job run automatically when all conditions pass, or does it wait for a user click/approval? Automated production deployment is continuous deployment; having a manual gate for each release is continuous delivery.

Common misconceptions to avoid:

- Calling every pipeline labeled CI/CD "continuous deployment." The name does not reveal whether the production job runs automatically; check the actual conditions.
- Assuming automated deployment to staging equals continuous deployment. Continuous deployment refers to production.
- Using a manual job while unintentionally leaving the pipeline unblocked. When a mandatory release gate is needed, explicitly declare `allow_failure: false` and verify the job's behavior in GitLab.
- Rebuilding the artifact at the production step. Promote the exact same verified artifact to ensure consistency and traceability.
- Automating production deployment without monitoring and recovery. A green pipeline only shows that declared steps succeeded; the system still needs post-deployment verification.

## 6. Self-Check Scenarios

**Scenario 1:** Every merge request runs unit tests and quality checks. Once merged into the default branch, the pipeline builds the application, automatically deploys to staging, and then waits for a release manager to click the production job. What type of workflow is this?

**Answer:** This is CI combined with continuous delivery. Production still has a manual release gate, so it is not yet continuous deployment.

**Scenario 2:** A pipeline automatically runs tests, builds, deploys to staging, checks staging health, and deploys to production as soon as all steps succeed. There is no manual approval for each release. What type of workflow is this?

**Answer:** This is continuous deployment, assuming the final job actually deploys to production and environment policies do not add a manual approval gate.

**Scenario 3:** A team has a `deploy_production` job with `when: manual`. The pipeline has completed all verification steps, but the release has not yet been deployed to production. What is automated, and what is still decided by humans?

**Answer:** The team has automated integration, verification, and release preparation; humans still decide the timing of production deployment. This is a continuous delivery model.

## Conclusion

CI focuses on frequent integration and early test feedback. Continuous delivery ensures verified changes are releasable, whereas continuous deployment automatically delivers qualifying changes to production. In GitLab, this difference can be identified by checking what triggers the pipeline, which job builds the artifact, which environment the deployment job targets, and whether the production job runs automatically or requires manual action. Choose an automation level aligned with your testing reliability, observability, and system recovery capabilities.
