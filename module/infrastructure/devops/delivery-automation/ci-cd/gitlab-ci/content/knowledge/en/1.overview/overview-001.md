# What GitLab CI/CD Is and Its Role in the Software Delivery Process

When a team develops software, the work does not end at the moment a developer finishes writing source code. Changes need to be integrated with the rest of the system, verified, packaged into a deployable version, and then delivered to the appropriate environment. If each step is performed manually in an ad-hoc manner, the team can easily miss steps, use the wrong configuration, or discover defects too late.

GitLab CI/CD helps automate that chain of work directly within GitLab's source code management workflow. The team describes the steps to be executed in the `.gitlab-ci.yml` configuration file; GitLab creates a pipeline from this configuration and assigns jobs to GitLab Runner for execution. As a result, every change can be verified through the same process, results are recorded, and output artifacts can be passed along to the release step.

In this practical module on designing GitLab CI/CD pipelines, learners progress from pipeline structure and how to declare jobs, stages, rules, and runners to building, testing, packaging, and deploying. Topics on artifacts, caching, secrets, merge requests, and release environments help complete a safe software delivery workflow.

## Learning Objectives

After this lesson, learners can:

- Explain CI, Continuous Delivery, and Continuous Deployment, and distinguish the goal of each concept.
- Describe the roles of `.gitlab-ci.yml`, pipeline, job, stage, and GitLab Runner.
- Present how GitLab CI/CD connects activities from source code changes to when the software is ready for release.
- Identify the roles of artifacts, cache, CI/CD variables, merge requests, and environments in the delivery process.
- Evaluate the benefits and limitations of CI/CD automation on release quality, speed, and reliability.

## From Source Code Change to Release

Imagine a team developing a web service. A developer fixes the login feature and pushes a commit to the repository. The team needs to answer several questions before bringing the change into the main branch:

- Does the source code follow conventions and can it be compiled or built?
- Do automated tests pass? Does the new change break existing functionality?
- Can a consistent software package be created for others to verify or deploy?
- Will the build be delivered to a testing environment or a production environment? Who has permission to perform that step?

If each person runs commands manually on their own machine, results can vary due to differences in tool versions, environment variables, or execution steps. A pipeline puts these steps into a declared and automatically executed workflow. When there is a commit or merge request, the pipeline can run checks, display pass or fail status, and store logs for the team to investigate when errors occur.

The general workflow can be illustrated as follows:

~~~mermaid
flowchart LR
    A["Commit / Push"] --> B["Pipeline created"]
    B --> C["Build and verify"]
    C --> D["Package artifact"]
    D --> E["Deploy to testing environment"]
    E --> F["Approval / release gate"]
    F --> G["Deploy to production"]
~~~

This is an illustrative flow. A project may have fewer or more steps, run security tests, run performance tests, build container images, or deploy to multiple environments. The actual pipeline depends on the application architecture, risk level, and the team's release policy.

## What Do CI and CD Mean?

CI/CD is a common term for two related sets of practices: continuous integration and continuous delivery or continuous deployment.

**Continuous Integration (CI)** is the practice of integrating source code changes into a shared branch frequently, followed by automatically building and testing them. The goal is to detect conflicts and integration errors early, when the scope of changes is still small and root causes are easy to trace. Effective CI requires appropriate automated tests; simply running a build command is not enough to prove that the software works correctly.

**Continuous Delivery** extends CI by keeping the software in a releasable state. After passing the verification steps, a version can be packaged and deployed whenever the organization decides. Promoting to production usually still has a control point such as a manual action, approval, or release window.

**Continuous Deployment** automatically deploys every change that passes all quality gates to production. This approach requires reliable testing, strong observability, and mechanisms to roll back or mitigate impact when incidents occur.

| Practice | Focus | Expected Outcome |
|---|---|---|
| Continuous Integration | Integrate and verify changes frequently | Defects are detected early; the shared branch always maintains a controlled integration state |
| Continuous Delivery | Prepare software so it can be released whenever decided | A tested and packaged version is ready for deployment |
| Continuous Deployment | Automatically deploy qualifying changes to production | Releases reach users without requiring manual release actions for each change |

Continuous Delivery and Continuous Deployment are often collectively referred to as CD. The recognizable difference is whether or not there is a human decision step to release to production after the pipeline completes. An organization can adopt CI and Continuous Delivery first, and only move to Continuous Deployment once its level of automation and risk control meets requirements.

## How Does GitLab CI/CD Organize Work?

GitLab CI/CD connects pipeline configuration in the repository with job execution infrastructure. The main components relate to one another as follows.

### The .gitlab-ci.yml Configuration File

`.gitlab-ci.yml` is where the pipeline is declared in YAML format. The file is usually located at the root directory of the repository. The configuration tells GitLab which jobs the pipeline has, what commands each job runs, which stage it belongs to, which execution environment it uses, which artifacts it needs, and under what conditions the job is included in the pipeline.

A configuration can start simple and evolve as the project needs additional testing, execution rules, security checks, or deployment. GitLab also supports splitting the configuration into included files so larger pipelines are easier to manage.

### Pipeline

A pipeline is a single execution of the CI/CD workflow created from the configuration. A pipeline is tied to a specific context, such as a commit on a branch, a merge request, a tag, or a scheduled run. The pipeline reflects the overall status and results of the jobs belonging to that run.

A repository can generate multiple pipelines based on different events and rules. For example, a pipeline for a merge request may focus on pre-merge checks, while a pipeline tied to a release tag may build a release package and deploy it.

### Job and Stage

A **Job** is the unit of work executed by a Runner. A job typically contains one or more commands in its `script` section—for example, running a linter, executing tests, building the application, or deploying.

A **Stage** is a logical grouping used to organize jobs into phases. Stages are declared in order. By default behavior, jobs within the same stage can run in parallel if enough Runners are available; the next stage begins once the previous stage completes successfully. A failed job usually stops the pipeline before subsequent stages run, unless the configuration allows different handling.

Therefore, a team can place independent checks in the same stage to save time, and then package only after the required checks pass. For complex pipelines, dependencies between jobs can also be declared in finer detail using `needs`.

### GitLab Runner

GitLab Runner is the program that picks up jobs from GitLab and executes them on registered machines or infrastructure. The Runner provides the environment to run scripts, collect logs, and report status back to GitLab. A properly configured pipeline can still remain in a `pending` state if no eligible Runner is available to pick up the job.

A Runner can use different executors, such as Shell, Docker, or Kubernetes. The executor determines how a job is run and the level of environment isolation. The YAML example below uses `image`, so it requires a Runner with an executor that supports container images, such as Docker or Kubernetes.

### Artifact, Cache, and CI/CD Variables

Jobs can produce data needed for subsequent steps:

- **Artifact** is job output retained by GitLab according to configuration, such as a build package, test report, or output files. Downstream jobs can download artifacts to continue processing; team members can also access artifacts according to permissions and retention periods.
- **Cache** helps reuse data across runs—typically dependency libraries or downloaded data—to reduce pipeline duration. Cache serves to speed up execution and may be refreshed or unavailable; cache should not be used to store mandatory outputs of a build.
- **CI/CD variables** pass configuration into jobs, such as environment names or connection details. Sensitive values should be managed in project or group CI/CD settings with appropriate scope, access permissions, and protection options. Do not place passwords, tokens, or private keys directly in the repository or print them to logs.

### Rules, Merge Requests, and Environments

Rules determine which jobs are added to a pipeline and under what conditions a job runs. This enables teams to distinguish work performed when pushing to a branch, opening a merge request, or creating a tag. Configurations need to be designed consistently to avoid creating unnecessary duplicate pipelines or skipping important checks.

A merge request is the coordination point for reviewing changes before merging. Pipeline status provides evidence of automated checks; reviewers can use those results alongside the diff and technical review to decide whether to accept the change.

An environment represents where the application is deployed, such as development, staging, or production. Associating deployment jobs with an environment helps track which version has been delivered to each environment. Critical environments can be protected using deployment permissions, approval conditions, and organizational operational rules.

## Minimal Pipeline Example

The configuration snippet below illustrates two stages: verification and packaging. Both `lint` and `unit_test` belong to the `verify` stage, so they can run in parallel if Runners are available. The `package` job belongs to the next stage and produces a sample artifact.

~~~yaml
stages:
  - verify
  - package

lint:
  stage: verify
  image: alpine:3.20
  script:
    - echo "Checking code style"

unit_test:
  stage: verify
  image: alpine:3.20
  script:
    - echo "Running unit tests"

package:
  stage: package
  image: alpine:3.20
  script:
    - mkdir -p dist
    - printf 'Build output\n' > dist/build.txt
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
~~~

In this example:

1. `stages` declares the order of pipeline phases.
2. `lint`, `unit_test`, and `package` are the names of the three jobs. Each job specifies a `stage` to define its position in the workflow.
3. `image` selects the container image as the environment for running commands. The Runner must support the corresponding executor and be able to pull this image.
4. `script` contains the commands to be executed. In a real project, the check and test sections invoke tools for the language or framework in use.
5. `artifacts.paths` specifies the output directory to save; `expire_in` sets the artifact retention period.

This example illustrates the structure. The two `echo` commands do not perform real linting or testing, and the file created in `dist/` is not a releasable application package. When applying this to a real project, replace them with actual build, test, and packaging commands, and precisely specify the output files to retain.

## What Role Does GitLab CI/CD Play in the Delivery Process?

GitLab CI/CD connects development activities with testing and operations through a repeatable workflow. Its role is reflected in several aspects.

**Standardizing how changes are verified.** Every commit or merge request in the same flow can be verified using the same configuration. The team reduces reliance on individual developers' memory and manual actions.

**Early, evidence-backed feedback.** Pipelines return status, logs, and reports from jobs. When a test fails, the team can investigate close to the time the change was introduced, rather than waiting until the final integration or release phase.

**Producing consistent outputs.** Building and packaging in a controlled environment allows downstream steps to use the exact same artifact that was created. This supports version traceability and reduces discrepancies between the tested package and the deployed package.

**Coordinating releases.** Deployment jobs can deliver the application to testing or production environments according to project rules. Teams can combine automation with manual actions, approvals, or permission restrictions for sensitive environments.

**Increasing workflow observability.** Pipeline history, job status, logs, and artifacts create an audit trail so the team understands which steps a change passed through, which step failed, and which version was produced.

**Supporting collaboration.** When pipeline status is attached to a merge request, developers and reviewers share a common signal on check results. Required conditions can be used to prevent changes that do not meet requirements from advancing in the merge workflow.

## Practical Example: Handling a Change in a Merge Request

A developer updates the payment API and opens a merge request. The team can organize the flow as follows:

1. The merge request pipeline runs formatting checks, static analysis, unit tests, and appropriate integration tests.
2. If a job fails, the status is displayed on the merge request. The developer inspects the logs, fixes the error, and pushes a new commit so the pipeline runs again.
3. Once required conditions are met, reviewers examine the change and decide to merge according to the team's process.
4. The pipeline on the main branch builds the package or container image, stores the output as an artifact, and can deploy to staging.
5. The team verifies the application on staging. Deployment to production takes place according to release policy, possibly requiring approval from authorized personnel.
6. After deployment, the team monitors the application using monitoring systems and handles any incidents if they arise.

In this flow, CI confirms that changes are integrated and tested; Continuous Delivery prepares a releasable version; and whether to automatically push every change to production is a decision regarding the organization's operating model.

## Limitations and Usage Principles

A green pipeline only indicates that the configured jobs completed according to their success conditions. It does not by itself prove that the software has no bugs. If the test suite lacks critical scenarios, test data is unrepresentative, or jobs only run placeholder commands, the pipeline can succeed while the product still has issues.

A pipeline also depends on the quality of the Runner infrastructure. A Runner running out of resources, losing connectivity, or failing to meet executor requirements can cause jobs to wait or fail even when the source code is not at fault. Therefore, it is necessary to monitor both the pipeline configuration and the capacity and reliability of the execution environment.

When building a workflow, teams should:

- Run valuable checks as early as possible and keep feedback fast enough for developers to act on.
- Choose clear execution conditions for branches, merge requests, tags, and schedules; verify that important release branches are not skipped.
- Store necessary artifacts with appropriate retention periods; use cache for regenerable data and use artifacts for outputs that must be handed off.
- Manage secrets according to least privilege, limit usage scope, and avoid exposing them in source code or logs.
- Separate testing and production environments; control who can deploy to critical environments.
- Combine automated testing with code review, post-deployment monitoring, and a rollback plan when a release encounters issues.

GitLab CI/CD provides the mechanism to automate and orchestrate the workflow, but the development team still has to decide what to verify, which release criteria are appropriate, and how to respond when the system encounters an incident.

## Key Takeaways

- CI automates frequent integration and verification of changes.
- Continuous Delivery keeps a version in a releasable state; Continuous Deployment automatically promotes qualifying changes to production.
- `.gitlab-ci.yml` describes the pipeline; a pipeline consists of jobs organized into stages; GitLab Runner executes jobs.
- Artifacts store job outputs for downstream use or download; cache accelerates runs by reusing regenerable data.
- Rules, merge requests, and environments help control when work runs, review changes, and track where software is deployed.
- Automation improves consistency and traceability, but final quality still depends on testing, configuration, security, and operations.

## Self-Check Questions

1. Why should a team run automated tests after every source code change instead of waiting until before release day?
2. How does Continuous Delivery differ from Continuous Deployment in the production deployment decision?
3. A pipeline has three stages: `verify`, `package`, and `deploy`. If a regular job in `verify` fails, what usually happens to the subsequent stages?
4. Why are artifacts suitable for passing build packages between jobs, while cache is suitable for speeding up dependency downloads?
5. A pipeline always passes, yet the application still fails when users use it. What causes related to test coverage or pipeline configuration should be examined?
