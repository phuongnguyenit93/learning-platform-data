# Variable and Runner Access Permissions When a Merge Request Comes from a Fork

A merge request (MR) from a fork lets contributors submit changes to an upstream repository without having write access to the target project. However, the MR pipeline must run code controlled by the contributor: the **.gitlab-ci.yml** file, build scripts, Dockerfiles, tests, and dependencies can all be modified. Therefore, access permissions for CI/CD variables and Runners must be understood based on the project where the pipeline actually executes.

GitLab has two ways to run pipelines for MRs from forks. By default, the pipeline runs in the fork project and uses the fork's configuration, resources, and variables. A member of the parent project can actively run a pipeline in the target project; in that case, the pipeline uses the CI/CD configuration from the fork's branch but uses the resources, variables, and permissions of the triggering user in the parent project. The second approach is useful for validating in the target environment, but carries the risk of exposing parent project secrets to untrusted code.

## 1. Forks, source projects, and target projects

A fork is a copy of a repository created in another namespace. When a contributor creates an MR from a fork to the parent project, three entities must be distinguished:

| Entity | Role |
|---|---|
| Source project | Fork project containing the contributor's branch and commits. |
| Target/parent project | Upstream project receiving the MR and where changes will be merged. |
| Project running the pipeline | Project owning the pipeline, settings, CI/CD variables, and Runner resources used for that run. |

The source project and target project always describe the two ends of the MR. The project running the pipeline can be either the source project or the target project, depending on how the pipeline was created.

~~~text
Contributor
    |
    v
Fork: contributor/checkout-service
    |  branch: feature/payment
    |  .gitlab-ci.yml and source code controlled by contributor
    |
    | Merge request
    v
Parent project: platform/checkout-service
    |  target branch: main
    |
    +-- Default pipeline: runs in the fork
    |
    +-- Parent project member selects Run pipeline:
        pipeline runs in the parent project but uses the fork's CI config
~~~

Properly distinguishing these three project contexts answers key questions: which variables can appear in a job, which Runner picks up the job, and under whose identity the job token's API permissions are evaluated.

## 2. Default behavior: pipeline runs in the fork project

When an MR from a fork is submitted to the parent project, GitLab creates the pipeline in the source project by default. This pipeline:

- Runs in the fork project, not in the target project.
- Uses the **.gitlab-ci.yml** file on the fork's branch.
- Uses the fork's CI/CD settings and resources.
- Uses project CI/CD variables configured in the fork.
- Displays a fork badge in the parent project's pipeline list.

Because the pipeline belongs to the fork project, it does not automatically receive the parent project's CI/CD variables. This is an important boundary allowing external contributors to run checks without implicitly reading upstream variables, tokens, or credentials.

For example, the parent project has:

| Variable | Where declared | Illustrative value |
|---|---|---|
| **REGISTRY_READ_TOKEN** | Parent project | Token to read a private registry |
| **DEPLOY_PRODUCTION_KEY** | Parent project, protected | Production deployment key |
| **TEST_API_URL** | Parent project | Internal testing endpoint |

When the pipeline runs in the fork, those parent project variables are not automatically provided to the job. If the fork creates a variable with the same name, the job only receives the value configured within the fork's scope and applicable sources for that pipeline.

This does not mean code in a fork is safe. Contributor scripts can still run arbitrary commands on any Runner the fork is permitted to use. If the fork has its own CI/CD variables, pipeline code can read those variables. Treat pipelines from forks as untrusted code and restrict the resources forks are allowed to use.

## 3. Running a pipeline in the parent project for an MR from a fork

Members of the parent project can actively trigger an MR pipeline in the target project. When doing so, the pipeline:

- Is created and runs in the parent project.
- Still uses the CI/CD configuration file on the fork's branch.
- Uses the parent project's CI/CD settings, resources, project variables, and Runners.
- Executes with the permissions of the parent project member who triggered the pipeline.

This mode helps test changes on Runners and configurations close to post-merge pipelines. However, **.gitlab-ci.yml** still comes from the fork. A contributor can edit that file to run scripts that read environment variables, access files on the Runner, or exfiltrate data. Simply running the pipeline in the parent project makes available project variables a potential target for malicious code.

### Conditions for running in the parent project

- The parent project's **.gitlab-ci.yml** must be configured to run merge request pipelines.
- The triggering user must be a member of the parent project with permission to run CI/CD pipelines; protected branches may require additional permissions.
- The fork project must be visible to the triggering user for the MR's Pipelines tab to appear.

In the GitLab UI:

1. Open the MR in the parent project.
2. Select the **Pipelines** tab.
3. Select **Run pipeline**.
4. Read the warning about running code from a fork in the parent project.
5. Accept and run only after reviewing the relevant changes.

GitLab displays a warning in this UI flow to remind reviewers of the risk. Creating a pipeline via the API or the **/rebase** quick action does not show the same confirmation warning; do not use those methods to bypass the safety review step.

### Comparing both execution modes

| Attribute | Default pipeline in fork | Pipeline triggered in parent project |
|---|---|---|
| Project owning the pipeline | Fork / source project | Parent / target project |
| CI configuration | Fork's branch | Still the fork's branch |
| Project CI/CD variables | Fork's variables | Parent project's variables |
| CI/CD settings and resources | Fork | Parent project |
| Runner | Runner usable by the fork | Runner usable by the parent project |
| Execution identity | Triggering user in fork context | Parent project member who triggered it |
| Primary risk | Fork code affects the fork's resources and variables | Fork code may attempt to steal parent project secrets or abuse its Runners |

Do not confuse a pipeline running in the parent project with the CI configuration becoming trustworthy. The configuration source is still the branch controlled by the contributor.

## 4. Which variables are accessible?

Variable scope depends on the project running the pipeline:

| Variable type | Default pipeline in fork | Pipeline run in parent project |
|---|---|---|
| Predefined variables | Yes, per fork context | Yes, per parent project and MR context |
| Variables declared in fork's **.gitlab-ci.yml** | Yes | Yes; configuration from the fork is used to create the pipeline |
| Fork's project variables | Yes, if applicable to the job | Not the source of project variables for pipelines in the parent project |
| Parent project's project variables | No | Can be provided to the pipeline |
| Group/instance variables | Per group/instance applying to the fork | Per group/instance applying to the parent project |
| Protected variables | Does not receive parent project's protected variables | Still subject to separate protected resource conditions; MRs from forks do not qualify for protected MR pipelines |

GitLab explicitly documents that when running a fork MR pipeline in the parent project, the parent project's project variables become available to the pipeline. Because the pipeline still executes CI configuration from the fork, this is a trust decision affecting project secrets.

### Masked does not mean unstealable

The **Masked** or **Masked and hidden** attribute obscures values when GitLab writes logs according to masking rules. It does not prevent scripts from reading variables and sending contents over the network. For example, malicious code can encode a variable before printing it, send it over HTTP, or write it into an artifact. In those cases, masking fails to protect the secret.

Do not place sensitive secrets in YAML variables because **.gitlab-ci.yml** is stored in the repository and can be read by contributors. Use protected variables or a secret manager for trusted pipelines, while restricting which jobs are granted access.

### Protected variables in MR pipelines

GitLab provides the **Allow merge request pipelines to access protected variables and runners** option, introduced in GitLab 18.1. When enabled, an MR pipeline accesses protected resources only if all of the following are satisfied simultaneously:

1. Both the source branch and the target branch are protected branches.
2. The triggering user has push or merge permissions on the target branch.
3. The source branch and target branch belong to the same project.

MRs from forks do not satisfy the same-project condition, so they cannot access protected variables and protected runners through this mechanism. This option does not turn an MR from a fork into a trusted pipeline.

Maintainers or Owners can manage this option under **Settings > CI/CD > Variables**, in the **Access protected resources in merge request pipelines** section. Keep this option disabled if your workflow has no clear need for it and cannot prove the protection conditions are met.

## 5. Which Runner executes the job?

A Runner is the execution environment for code declared by the pipeline. Runner access is tied to the project owning the pipeline and the Runner configuration applied to that project.

### Default pipeline in fork

Jobs are queued for Runners usable by the fork, such as:

- Project Runners attached to the fork.
- Group Runners of the namespace containing the fork, if shared with that project.
- Instance Runners enabled for the fork and matching the job's tags.

A fork may lack dedicated Runners, have shared Runners disabled, or have no Runner matching tags. When that happens, the job stays pending until a suitable Runner is available or the configuration is adjusted.

### Pipeline run in parent project

Jobs use Runners and resources that the parent project is allowed to use. This allows testing on the organization's standardized Runners. However, because job code still comes from the fork, parent project Runners must be protected against untrusted code.

Do not let pipelines from forks run on Runners shared with deployment keys, Docker sockets, cloud credentials, or workspaces of other projects. With self-managed Runners, a job can execute arbitrary code; an improperly isolated Runner can expose data from other jobs or projects.

### Protected runners

Protected Runners are configured to pick up jobs only from protected refs per Runner policy. In MR pipelines, using protected Runners is subject to the same protection conditions already noted: both branches must be protected, the triggering user must have push/merge rights on the target, and both branches must belong to the same project. MRs from forks cannot use protected runners via the protected MR resources mechanism.

If a job fails to run on the expected Runner, check:

- Is the Runner assigned to the project owning the pipeline?
- Is the Runner online and allowed to run jobs?
- Do the job's tags match the Runner's tags?
- Is the Runner marked as protected?
- Is the pipeline running in the fork or the parent project?
- Does the project or group have appropriate Runners enabled?

Do not remove tags or disable Runner protection just to resolve a pending state. First identify which project owns the pipeline and the trust level of the source code.

## 6. Identifying context with predefined variables

In MR pipelines, GitLab provides variables describing the source project and target project. You can use them to log the execution context without printing secrets:

~~~yaml
inspect_mr_context:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - printf 'Pipeline project: %s (%s)\n' "$CI_PROJECT_PATH" "$CI_PROJECT_ID"
    - printf 'MR source: %s (%s)\n' "$CI_MERGE_REQUEST_SOURCE_PROJECT_PATH" "$CI_MERGE_REQUEST_SOURCE_PROJECT_ID"
    - printf 'MR target: %s (%s)\n' "$CI_MERGE_REQUEST_TARGET_PROJECT_PATH" "$CI_MERGE_REQUEST_TARGET_PROJECT_ID"
    - printf 'Pipeline source: %s\n' "$CI_PIPELINE_SOURCE"
~~~

The **CI_MERGE_REQUEST_SOURCE_PROJECT_ID** and **CI_MERGE_REQUEST_TARGET_PROJECT_ID** variables indicate both ends of the MR. **CI_PROJECT_ID** and **CI_PROJECT_PATH** describe the project context currently owning the pipeline. When the pipeline runs by default in the fork, the project context is the fork; when a parent project member triggers the pipeline in the parent, the project context is the parent project.

You can compare source and target project IDs to detect cross-project MRs:

~~~yaml
classify_mr:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - |
      if [ "$CI_MERGE_REQUEST_SOURCE_PROJECT_ID" != "$CI_MERGE_REQUEST_TARGET_PROJECT_ID" ]; then
        echo "Cross-project merge request"
      else
        echo "Merge request from a branch in the same project"
      fi
~~~

This comparison helps classify same-project MRs versus MRs from forks. It does not prove source code is trustworthy, nor does it replace GitLab permission settings. Do not use conditions inside **.gitlab-ci.yml** as the sole safeguard for protecting secrets, because contributors can edit that exact configuration file.

## 7. Configuring merge request pipelines properly

For GitLab to create MR pipelines, the project's **.gitlab-ci.yml** needs job **rules** or **workflow:rules** matching **CI_PIPELINE_SOURCE == "merge_request_event"**. The condition must appear directly in the main **.gitlab-ci.yml** file; placing it only inside included files does not satisfy the MR pipeline trigger requirement.

Example:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_TAG'

stages:
  - verify

mr_checks:
  stage: verify
  script:
    - ./scripts/lint.sh
    - ./scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

This is a minimal configuration to run check jobs in MR pipelines while still allowing branch/tag pipelines. In real repositories, evaluate rules to avoid running both branch pipelines and MR pipelines simultaneously for a single push. More importantly, do not add production deployment jobs or jobs holding secrets to MR pipelines just because check jobs are working.

Separate jobs by trust level:

~~~yaml
stages:
  - verify
  - publish

mr_tests:
  stage: verify
  script:
    - ./scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

publish_release:
  stage: publish
  script:
    - ./scripts/publish.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
~~~

The publish job only runs on the protected default branch or a protected tag. This rule reduces the chance of release jobs running in regular MR pipelines. Nevertheless, protected variables, protected Runners, user permissions, and CI configuration reviews remain necessary layers of control; do not treat **rules** as the sole security boundary.

## 8. Risks of running fork code in the parent project

When a parent project member clicks **Run pipeline** for an MR from a fork, GitLab uses the CI configuration from the fork's branch while supplying the parent project's resources and variables. Untrusted code can exploit this combination in many ways:

- Modifying **script**, **before_script**, or **after_script** to read environment variables.
- Altering Dockerfiles or build tools to extract credentials during build time.
- Adding dependencies with lifecycle scripts that execute during installation.
- Sending tokens over HTTP, DNS, or another network channel.
- Writing sensitive data into artifacts, caches, or logs.
- Using the triggering user's permissions to call the GitLab API or access authorized resources.
- Abusing self-managed Runners to read files, sockets, caches, or leftover data from other jobs if the environment is not isolated.

Before running a pipeline in the parent project, review at least:

1. **.gitlab-ci.yml** and every included file that was changed or could be changed.
2. Shell scripts, Makefiles, Dockerfiles, and build configurations.
3. Dependency manifests and lockfiles, especially scripts that execute automatically upon installation.
4. Commands that could read the environment, filesystem, Docker socket, or metadata services.
5. Jobs with permissions to publish, deploy, access cloud resources, or trigger downstream pipelines.

If the source code cannot yet be verified, let the pipeline run in the fork with restricted variables and Runners, or ask the contributor for additional test evidence. Only use a parent pipeline after the reviewer understands and accepts the risk.

## 9. Reducing privileges and isolating Runners

A secure configuration should segregate environments by trust level:

| Job group | Trust level | Suggested Runner and permissions |
|---|---|---|
| Lint, unit tests from forks | Untrusted | Ephemeral or isolated Runners; no secrets; no host sockets or deploy permissions. |
| Integration tests requiring internal services | Conditional | Provide only test endpoints and test credentials; network allowlists; mock data. |
| Image builds for review | Conditional | Isolated Runners, dedicated staging registry, and repository-scoped push tokens. |
| Publish release | Trusted | Protected branch/tag, protected Runners, least-privilege push permissions, and dedicated release credentials. |
| Production deploy | High trust | Protected environments, proper approvals, secrets managers, and dedicated Runners. |

For self-managed Runners:

- Prefer ephemeral Runners or job environments destroyed after every run.
- Do not share shell executors across projects with different trust levels.
- Do not mount the host's Docker socket into untrusted jobs.
- Restrict privileged mode; enable it only for jobs that truly need it and on dedicated Runners.
- Do not leave cloud credentials, SSH keys, or production config files on a filesystem readable by jobs.
- Clean up workspaces, caches, and temporary data between jobs per Runner policy.
- Restrict network egress if jobs do not need Internet or internal service access.

A Runner is not an absolute security sandbox. Host read/write permissions, executor type, cache backend, networking, and workspace cleanup determine the actual level of isolation.

## 10. Controlling the ability to run fork pipelines in the parent project

If an organization prohibits members from running fork pipelines in the parent project, this capability can be disabled via the Projects API using the **ci_allow_fork_pipelines_to_run_in_parent_project** attribute.

This setting prevents creating new pipelines for MRs from forks in the parent project. Pipelines created prior to disabling are unaffected; when retrying old jobs, jobs still use the original pipeline's context. Therefore, after changing the policy, review any still-active old pipelines and handle them according to project procedures.

Disabling parent pipelines does not prevent default pipelines from running in the fork. It only removes the path for executing fork code with the parent project's resources and variables via this action.

## 11. Troubleshooting common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| MR from fork does not see parent project variables | Pipeline is running in the fork by default. | Check which project owns the pipeline; do not copy secrets into the fork as a workaround. |
| Job in parent pipeline receives parent project variables | A member ran the pipeline in the parent project; CI config is still taken from the fork. | Review prompt acceptance and audit configuration before running. |
| Fork MR cannot use protected variable | MR from fork does not satisfy the source/target same-project condition. | Keep protected resources dedicated to trusted pipelines; do not lower protection to make jobs run. |
| Job stays pending even though parent project has Runners | Pipeline actually runs in the fork or Runners do not match tags/visibility. | Check project context, tags, Runner status, and sharing permissions. |
| Protected Runner does not pick up MR job | Branches are not protected, triggering user lacks permissions, or MR comes from a fork. | Check the three protected MR resource conditions; fork MRs do not qualify. |
| Running pipeline in parent is rejected | Triggering user is not a member or lacks pipeline execution permissions. | Confirm membership, pipeline permissions, and protected branch permissions. |
| No warning shown when running pipeline from fork | Pipeline was created via API or **/rebase** quick action. | Do not treat missing warnings as a sign of safety; review code and control API callers. |
| Valid pipeline still shows deployment jobs in MR | Job **rules** allow unintended pipeline sources or fork config modified rules. | Audit workflow/job rules and enforce protection via project settings and protected resources. |
| Disabled parent fork pipelines, yet old jobs can still be retried | Pipeline was created before the setting was turned off. | Handle existing pipelines; the setting applies only to new pipelines. |

When investigating, record the MR URL, source/target project IDs, project owning the pipeline, pipeline source, triggering user, Runner ID, job tags, and relevant variable names. Do not record secret values in logs or tickets.

## 12. Hands-on exercise

Create a parent project and a test fork containing no real data. Perform these tasks:

1. In the parent project, create a non-sensitive CI/CD variable named **PARENT_MARKER**.
2. Create a fork and add a job printing **CI_PROJECT_PATH**, **CI_PROJECT_ID**, **CI_MERGE_REQUEST_SOURCE_PROJECT_PATH**, and **CI_MERGE_REQUEST_TARGET_PROJECT_PATH**.
3. Create an MR from the fork to the parent project and observe which project runs the default pipeline.
4. Confirm the job does not receive the parent project's **PARENT_MARKER** when the pipeline runs in the fork.
5. Create a separate test variable in the fork and observe the job receiving the value from the fork context.
6. Review **.gitlab-ci.yml** in the MR. Only after understanding the commands executed should a parent project member try clicking **Run pipeline** in the Pipelines tab.
7. Observe the project owning the pipeline changing to the parent project and check **CI_PROJECT_ID** along with project variables in that context.
8. Do not use real secrets in the test; create a non-sensitive marker variable to confirm the project boundary.
9. If you have self-managed Runners, configure an isolated test Runner for the fork and a trusted Runner for the parent project; compare which Runner picks up the job.
10. Enable protected branches for source/target branches in the same project on an internal MR and verify protected resource access conditions; then compare with an MR from a fork.
11. Disable running fork pipelines in the parent via the Projects API on the test project and confirm creating new parent pipelines is no longer available.

Record the project context, available variables, selected Runner, and triggering user for each run. Do not use production variables or Runners serving real systems.

## 13. Self-check

- [ ] I can distinguish the source project, target project, and the project owning the pipeline.
- [ ] I understand that the default pipeline for an MR from a fork runs in the fork and uses the fork's variables and resources.
- [ ] I understand that a parent pipeline still uses the CI configuration from the fork's branch.
- [ ] I can explain why running a pipeline in the parent can expose project variables.
- [ ] I know protected variables and protected runners have specific prerequisites, and fork MRs cannot access them.
- [ ] I know the conditions for protected MR resources: both branches protected, triggering user has push/merge permissions on target, and both branches belong to the same project.
- [ ] I know how to inspect Runners by project context, tags, protection, and status.
- [ ] I know to review **.gitlab-ci.yml**, scripts, Dockerfiles, and dependencies before running fork code in the parent.
- [ ] I do not treat Masked as a measure that prevents scripts from stealing secrets.
- [ ] I know to restrict deploy and publish jobs to protected refs and trusted Runners.
- [ ] I know how to prevent creating new parent pipelines for MRs from forks via the Projects API.

## References

- [GitLab Docs: Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Pipeline security](https://docs.gitlab.com/ci/pipeline_security/)
- [GitLab Docs: Configuring runners](https://docs.gitlab.com/ci/runners/configure_runners/)
- [GitLab Docs: Security for self-managed runners](https://docs.gitlab.com/runner/security/)
- [GitLab Docs: Projects API](https://docs.gitlab.com/api/projects/)
