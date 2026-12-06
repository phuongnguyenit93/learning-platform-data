# CI_JOB_TOKEN: Permission Scope and Job-Lifecycle Expiration

Each running job in GitLab CI/CD can use a short-lived credential called **CI_JOB_TOKEN**. GitLab automatically generates this token right before the job executes and injects it into the environment as a predefined variable. The token allows the job to perform certain GitLab-supported operations, such as reading a repository, downloading artifacts, or accessing the package registry without storing a long-lived personal access token in the project.

CI_JOB_TOKEN permissions are constrained on both sides: the user who triggered the pipeline must have permission to perform the action, and the target project must allow the source project to use its job token for cross-project resource access. The token is valid only while the job is running. Understanding these two constraints helps you design pipelines with the right permissions and avoid turning a short-lived token into an uncontrolled long-lived secret.

## 1. When Is CI_JOB_TOKEN Issued?

When a job is about to start, GitLab creates a unique token and provides it to the job via the predefined variable **CI_JOB_TOKEN**. The token remains valid while the job is running. When the job finishes, the token's access rights are revoked and the token can no longer be used.

The lifecycle can be visualized as follows:

~~~mermaid
flowchart TD
    A["Job is queued"] --> B["Runner starts executing job"]
    B --> C["GitLab issues a job-specific CI_JOB_TOKEN"]
    C --> D["Script uses token to call permitted resources"]
    D --> E{"Is job still running?"}
    E -->|Yes| D
    E -->|No: finished, failed, or canceled| F["GitLab revokes token permissions"]
    F --> G["Token can no longer be used"]
~~~

Key consequences to remember:

- The token is not a fixed value per project or pipeline; each job execution receives its own token.
- A job waiting for a Runner is not yet in the execution phase to use a token.
- A manual job receives a token only when a user starts running that job.
- A retried job executes again and receives a token for that execution; do not save a token from a previous run for reuse.
- Jobs in downstream pipelines also use the token issued by GitLab for each specific job when it runs.
- After a job finishes, saving the token into artifacts, caches, logs, or config files does not extend the token's lifetime.

CI_JOB_TOKEN is a credential for a single job execution. If a task needs to access GitLab after the job ends, design that task to run in another job or use an identity mechanism suited to the required duration and permissions.

## 2. Who Does the Token Represent and What Permissions Does It Have?

CI_JOB_TOKEN inherits the access level corresponding to the user who triggered the pipeline, but it can access only a smaller subset of GitLab resources than a personal access token. The triggering user may be the person who pushed a commit, the person who clicked to run a manual job, or the owner of a pipeline schedule. That user must have the required role and permissions for the requested resource.

This means CI_JOB_TOKEN is not a service account with fixed permissions. Two pipelines running on the same commit but triggered by two users with different roles can receive different access outcomes.

| Scenario | Identity affecting permissions |
|---|---|
| Pipeline created after pushing a commit | The user who performed the push |
| User clicks to run a manual job | The user who triggered the manual job |
| Pipeline running on a schedule | The owner of the schedule |
| Job accesses resources of another project | The triggering user's identity, combined with the target project's job token policy |

For example, a job calls the API to list merge requests of another project. Even if the source project has been added to the target project's allowlist, the request can still be denied if the triggering user does not have permission to read merge requests in the target project.

Therefore, check the source project, target project, and triggering user when troubleshooting `401` or `403` errors. Inspecting the token value alone is not enough to determine effective permissions.

## 3. Supported Operation Scope

CI_JOB_TOKEN works only with features and endpoints permitted by GitLab. Common resource groups include:

| Resource | Usage examples |
|---|---|
| Repository | Clone private repositories or read certain supported repository endpoints. |
| Job artifacts | Download artifacts from another job when permitted by the endpoint and permissions. |
| Package registry | Download or access packages through supported registries. |
| Container registry | Authenticate with the registry attached to the job's project via CI_REGISTRY_PASSWORD. |
| Releases and deployments | Access certain supported releases, deployments, and environments APIs. |
| Merge requests and commits | Read certain endpoints to retrieve information for the pipeline. |

CI_JOB_TOKEN does not replace a personal access token for all APIs. GitLab maintains a list of supported endpoints; an endpoint not on that list does not automatically become available just because the triggering user has the Maintainer role. The token also cannot be used to authenticate GraphQL requests.

When calling the REST API, use the **JOB-TOKEN** header:

~~~yaml
inspect_repository:
  stage: test
  image: curlimages/curl:8.12.1
  script:
    - |
      set -eu
      curl --fail --silent --show-error \
        --header "JOB-TOKEN: $CI_JOB_TOKEN" \
        "$CI_API_V4_URL/projects/$CI_PROJECT_ID/repository/branches"
~~~

This example reads the branch list of the current project. The endpoint must be on the supported list and the triggering user needs corresponding read permissions. Do not pass the token in a query string because URLs are often recorded in proxy logs, history, or observability systems; the `JOB-TOKEN` header is the recommended method.

For Git clone over HTTPS, GitLab supports using username **gitlab-ci-token** and CI_JOB_TOKEN as the password:

~~~sh
git clone https://gitlab-ci-token:$CI_JOB_TOKEN@gitlab.example.com/group/project.git
~~~

Clone only necessary repositories and avoid enabling shell tracing when commands contain tokens. GitLab masks the token in job logs, but log masking does not protect the token from malicious scripts or other processes that can read the job's environment.

## 4. Access Within the Same Project vs. Across Projects

Within the same project, a job token can use GitLab-supported features provided the triggering user has permission to perform the operation.

When accessing another project, you must also consider the target project's **CI/CD job token allowlist**. The allowlist specifies which projects or groups are permitted to use tokens from their pipelines to authenticate against the target project.

Example:

~~~text
Project A: shared-library
  - Stores shared packages
  - Is the target project owning the resource to be read
  - Allowlist contains Project B

Project B: checkout-service
  - Runs the pipeline
  - Job uses CI_JOB_TOKEN to download a package from Project A
  - Is the source project added to Project A's allowlist
~~~

The allowlist is configured on the **target project**, which holds the resource being protected. If Project B needs to read a package from Project A, add Project B to Project A's allowlist. Adding Project A to Project B's allowlist does not grant access in that direction.

By default, a project's allowlist includes only the project itself. When cross-project access is needed, a user with Maintainer or Owner permissions on the target project can open **Settings > CI/CD > Job token permissions**, locate **CI/CD job token allowlist**, and add the source project or group.

Adding a project or group to the allowlist only allows the source project to use a job token to request access. It does not grant an additional role to the pipeline's triggering user. That user must still be a member of the target project and have the required permissions for the operation.

For public or internal projects, some public resources may be accessible via a job token from a project not in the allowlist, depending on resource visibility settings. GitLab Self-Managed administrators can also enforce a mandatory allowlist policy across the entire instance.

## 5. Restricting Permissions with Fine-Grained Permissions

The allowlist determines which projects or groups are allowed to send job tokens to the target project. For supported REST API endpoints, GitLab also provides **fine-grained permissions** to explicitly limit which resources and operations the token is allowed to perform.

Fine-grained permissions were introduced as an experiment in GitLab 17.10, moved to beta in 18.0, and reached Generally Available in GitLab 18.3. When a project enables this feature, administrators can add a project or group to the allowlist and select the specific API permissions to grant.

For example, if Project B only needs to download packages from Project A, grant the appropriate package read permission such as **READ_PACKAGES** when that endpoint is supported. Do not grant package administration, repository, or deployment permissions if the job does not need those actions.

Configuration steps on the target project:

1. Open **Settings > CI/CD**.
2. Expand **Job token permissions**.
3. Under **CI/CD job token allowlist**, select **Add**.
4. Choose the source project or group that needs access.
5. If fine-grained permissions are enabled, select the required API permissions for that project/group.
6. Save the changes and test with a verification job using the appropriate triggering user identity.

Fine-grained permissions apply only to REST API endpoints on GitLab's supported list. For features without a corresponding fine-grained permission, check the current endpoint documentation and job token policies before designing the pipeline.

## 6. Using the Token for Packages and Artifacts

A common use case is a job in a service project needing to download a package produced by a shared library project. The job can call the package registry using CI_JOB_TOKEN:

~~~yaml
download_shared_package:
  stage: test
  image: curlimages/curl:8.12.1
  variables:
    PACKAGE_PROJECT_ID: "2468"
  script:
    - |
      set -eu
      curl --fail --silent --show-error \
        --header "JOB-TOKEN: $CI_JOB_TOKEN" \
        "$CI_API_V4_URL/projects/$PACKAGE_PROJECT_ID/packages"
~~~

The project hosting the package is the target project. Add the project running the pipeline to the package project's allowlist, verify that the triggering user has permission to read packages, and confirm the endpoint is supported. If fine-grained permissions are enabled, grant the appropriate package read permission.

For artifacts, a job can download artifacts from another job using GitLab-permitted endpoints. Specify the correct project, job, or ref and use the `JOB-TOKEN` header. The token does not open access to download every artifact on the instance; target project, visibility, allowlist, and triggering user permissions still apply.

Do not save CI_JOB_TOKEN into a dotenv file to pass it to a later job. The later job will receive its own new token. If you need to pass data between jobs, pass artifacts or metadata; let each job use its own token when authentication is needed.

## 7. Git Push Using CI_JOB_TOKEN

By default, CI_JOB_TOKEN is not permitted to push commits to a repository. A project can enable the **Allow Git push requests to the repository** option under Job token permissions. For same-project push workflows, the token must be generated from a pipeline running in that same project; token permissions still depend on the triggering user. Pushing from another project requires also enabling cross-project push and meeting separate allowlist conditions.

When a push succeeds using CI_JOB_TOKEN, GitLab does not trigger a new CI/CD pipeline in the target project. This behavior must be accounted for if a release pipeline relies on a new commit to trigger the next workflow.

GitLab also supports configuring cross-project pushes in versions with that feature. This requires separate settings on the target project, an allowlist entry, and repository write permissions for the source project. Enable it only when the workflow genuinely requires it, because a compromised pipeline could use write access to alter another project's source code.

## 8. The Token Is Not a Long-Lived Secret

CI_JOB_TOKEN has a short lifetime, yet it remains a credential that can be abused while the job is running. GitLab masks the token in job logs and grants access only during job execution; these measures reduce risk but do not prevent malicious code from reading the variable and sending the token outside.

Apply these principles:

- Do not print the token, do not enable tracing while handling the token, and do not place the token in URLs when headers can be used.
- Do not write the token to artifacts, caches, dotenv reports, log files, or commits.
- Do not pass the token to external systems unless that system needs GitLab access.
- Limit job execution time and the permissions of triggering users.
- Use isolated Runners for untrusted source code; avoid shared host shell executors and privileged Docker on reused Runners.
- Restrict the allowlist to the exact projects needing access, preferring specific projects over broad groups when only one project needs access.
- Enable fine-grained permissions and grant least privilege where endpoints support it.
- Monitor the job token authentication log to see which projects have used tokens to access the target project.

If a token is exposed, terminate the job holding the token and address the root cause of the leak. Once the job ends, the token is no longer valid; however, inspect logs, Runners, and resources accessed while the token was active.

## 9. Monitoring Job Token Usage

GitLab provides a **job token authentication log** on the target project to track other projects that have used CI_JOB_TOKEN to authenticate against it. This logging feature was introduced in GitLab 17.6.

To view the log:

1. Open the target project.
2. Go to **Settings > CI/CD**.
3. Expand **Job token permissions**.
4. Find the **Authentication log** section.
5. View the list of accessing projects or download the CSV for a full inspection.

Logs help identify cross-project access sources and spot projects that no longer need token access. Periodically review the allowlist, remove unused projects, and audit the permissions of users triggering pipelines.

## 10. Troubleshooting Common Errors

| Symptom | Possible cause | Check and resolution |
|---|---|---|
| API returns 401 Unauthorized | Token is no longer valid, job has ended, or authentication header is wrong. | Call the API while the job is running and use the `JOB-TOKEN` header. |
| API returns 403 Forbidden | Triggering user lacks permission, source project is not in the allowlist, or endpoint does not support job tokens. | Check the triggering user's identity, permissions on the target project, allowlist, and supported endpoint list. |
| Source project is in the allowlist but still denied | Allowlist does not grant user roles; triggering user lacks permission for the operation. | Grant appropriate membership role on the target project and check fine-grained permissions if enabled. |
| Job can download packages but cannot read another API | Job tokens support only a specific set of endpoints. | Verify whether the endpoint supports CI_JOB_TOKEN and the corresponding fine-grained permission. |
| Downstream/later job cannot use previous job's token | The token is valid only during the lifecycle of the job that created it. | Have the later job use its own CI_JOB_TOKEN issued when it starts. |
| Scheduled pipeline has different permissions than push pipeline | Schedule owner's identity differs from the user pushing commits. | Check the schedule owner and that account's permissions. |
| Job cannot access internal resources | Triggering user is an external user or not a member of the target project. | Check membership status and the target project's visibility settings. |
| GraphQL returns authentication error | CI_JOB_TOKEN cannot be used to authenticate GraphQL requests. | Use a supported REST API endpoint or another suitable authentication mechanism. |

When investigating, record the source project, target project, job ID, pipeline source, triggering user, endpoint, allowlist status, and HTTP status code. Never include real tokens in tickets or diagnostic logs.

## 11. Hands-On Exercise

Create two test projects:

1. Project A holds a shared private package or repository.
2. Project B runs a pipeline and needs to read resources from Project A.

Perform these steps:

1. Create a job in Project B and use CI_JOB_TOKEN with the `JOB-TOKEN` header to call a supported REST API endpoint in Project B.
2. Call the same endpoint on Project A and observe the result when Project B is not yet in the allowlist.
3. Add Project B to Project A's CI/CD job token allowlist.
4. Re-run the job as a user with read permission in Project A; confirm the request succeeds.
5. Try running the pipeline as a user lacking the required permissions and compare the result.
6. If the project supports fine-grained permissions, restrict Project B's permission to the required package-read endpoint and test another endpoint to observe the difference.
7. Record when the job starts and finishes; attempt to use the token after the job finishes in a safe test environment and confirm the token is no longer accepted.
8. Open Project A's Authentication log and locate Project B in the list of access sources.

Do not test with production tokens or resources containing real data. Use mock projects and packages to observe permission behavior without risking live systems.

## 12. Self-Check

- [ ] I know GitLab generates a unique CI_JOB_TOKEN when each job starts executing.
- [ ] I can explain why the token expires once the job finishes.
- [ ] I understand token permissions depend on the triggering user and the set of GitLab-supported endpoints.
- [ ] I can distinguish between the source project and target project in cross-project access.
- [ ] I know the allowlist does not automatically grant extra permissions to the triggering user.
- [ ] I know fine-grained permissions restrict REST API endpoints when the feature is enabled.
- [ ] I know how to authenticate REST API requests using the `JOB-TOKEN` header and understand GraphQL is not supported.
- [ ] I do not save the token into artifacts, caches, dotenv files, or logs.
- [ ] I know how to inspect the Authentication log and troubleshoot `401`/`403` errors.

## References

- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: Fine-grained permissions for CI/CD job tokens](https://docs.gitlab.com/ci/jobs/fine_grained_permissions/)
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab Docs: Job token authentication log](https://docs.gitlab.com/ci/jobs/ci_job_token/#job-token-authentication-log)
