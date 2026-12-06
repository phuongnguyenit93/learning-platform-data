# Allowing Cross-Project Access and Controlling the Allowlist

In a CI/CD workflow, one project may need to read source code, download artifacts, or fetch packages from another project. For example, an application project needs to consume a shared configuration library; a deployment project needs to download artifacts produced by a build project; or one repository's pipeline needs to call the API of a release-management repository.

GitLab provides `CI_JOB_TOKEN` so a job can authenticate against certain GitLab resources. For cross-project access, the target project controls which projects or groups are permitted to use their job tokens via the **CI/CD job token allowlist**. Granting access must combine the allowlist, the pipeline triggering user's permissions, and the token's permissions for specific endpoints.

In the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, learners design pipelines to build, test, package, and deploy software securely. This lesson focuses on enabling cross-project access, managing allowlists, scoping endpoints with fine-grained permissions, and auditing authentication events.

## 1. Access Model Between Source Project and Target Project

Suppose there are two projects:

- **Project A – `apps/storefront`:** contains the application and runs the pipeline.
- **Project B – `platform/shared-assets`:** contains a configuration library or artifacts that the application needs to use.

When a job in Project A uses `CI_JOB_TOKEN` to read resources from Project B, Project B is the **target project**. Project A is the **source project** that generates the token.

Keep in mind that the allowlist is configured on the target project. If A needs to access B, add A to B's allowlist. Adding B to A's allowlist does not open access in the reverse direction.

```mermaid
flowchart LR
  A["Project A: storefront"] -->|"Pipeline issues CI_JOB_TOKEN"| T["CI_JOB_TOKEN"]
  T -->|"Requests resource read"| B["Project B: shared-assets"]
  B --> C{"Is Project A in allowlist?"}
  C -->|Yes| D{"Does job runner user have permission?"}
  C -->|No| X["Deny"]
  D -->|Yes| E{"Is endpoint permitted?"}
  D -->|No| X
  E -->|Yes| F["Allow access"]
  E -->|No| X
```

A cross-project request succeeds only when all relevant conditions are satisfied:

1. The source project or a group containing the source project is listed in the target project's allowlist, unless public/internal resources are configured to permit broader access.
2. The pipeline triggering user has the permissions required for the action on the target project. For private resources or features restricted to project members, this user must be a member with a sufficient role.
3. The accessed endpoint or feature supports `CI_JOB_TOKEN` authentication.
4. If the target project uses fine-grained permissions, the source project's entry must be granted the specific permission for that endpoint.
5. Instance-level security configurations, if any, do not block access.

The allowlist determines which source projects are permitted to present a job token to the target project. It does not automatically grant Developer, Reporter, or administrative roles to members of the source project.

## 2. How Does CI_JOB_TOKEN Work?

When a job is about to run, GitLab creates a unique token and places it in the `CI_JOB_TOKEN` environment variable. The token is valid while the job is running; once the job ends, token access is revoked.

The token receives the access level corresponding to the user who triggered the pipeline, but it works only with a GitLab-supported subset of features and APIs. It is not equivalent to a Personal Access Token and cannot call every REST API or GraphQL API by default.

The triggering user can be the person who pushed a commit, the person who ran a manual job, or the owner of a scheduled pipeline. When the token accesses the target project, GitLab checks that user's permissions on the requested resource. Therefore, a pipeline triggered by a low-privilege account may fail to download a resource even when the source project is on the allowlist.

For example, a triggering user with the Reporter role in Project B can download certain readable artifacts. If the job needs to perform an action requiring Developer or Maintainer, the allowlist cannot elevate that user's privileges.

Key properties:

| Property | Meaning |
| --- | --- |
| Lifetime | Token is valid only while the job is running. |
| Permission identity | Permissions are based on the user who triggered the pipeline. |
| Resource scope | Only GitLab-supported features and endpoints. |
| Cross-project access | Source project must be in the target project's allowlist if the resource requires this restriction. |
| GraphQL | Do not use `CI_JOB_TOKEN` to authenticate GraphQL requests. |
| Expiration | Do not save the token for reuse after the job completes. |

## 3. Configuring the CI/CD Job Token Allowlist

Each project has its own allowlist. By default, a project's allowlist contains only the project itself. When another project needs access, a user with management permissions on the target project adds the source project or source group to the list.

Perform these steps on the **target project**:

1. Open the project whose resources need to be shared.
2. Select **Settings > CI/CD**.
3. Expand **Job token permissions**.
4. Under **CI/CD job token allowlist**, select **Add**.
5. Choose **Group or project**.
6. Enter the full path of the source group or project, such as `apps/storefront`.
7. Confirm adding it to the allowlist.

The person configuring this needs the Maintainer or Owner role on the target project. For private or internal source projects, the person performing the action also needs appropriate access to the source project.

On GitLab Self-Managed and GitLab Dedicated, instance administrators can enforce a mandatory allowlist policy across all projects. Depending on instance configuration, the option allowing any group/project to access may not appear. Do not disable the allowlist merely to work around an access error; doing so widens token scope and weakens the ability to restrict source pipelines.

For example: if a pipeline in `apps/storefront` needs to download artifacts from `platform/shared-assets`, open Settings on `platform/shared-assets` and add `apps/storefront` to the allowlist.

Once configured, jobs in the source project can use the token to authenticate with permitted resources in the target project. Test the exact operation needed, such as downloading an artifact or reading a repository, to verify permissions match.

### Adding a project vs. adding a group

You can add either a specific project or an entire group:

| Option | Permitted scope | When to use |
| --- | --- | --- |
| Project | Only pipelines from the specified project | One specific application or repository needs access. |
| Group | All projects in the group and all nested subgroups at every level | Multiple projects in a product group share the same need to access the resource. |

When you add a group, the scope also includes projects created inside that group or its subgroups in the future. GitLab evaluates group membership at the time the token is used. Therefore, adding a large group can expose access to newly created repositories that the administrator has not yet reviewed.

GitLab currently enforces a limit of up to 200 group entries and 200 project entries in the allowlist; the two limits are counted separately. If a list approaches the limit, review duplicate entries or consider an appropriate group structure.

Prefer adding only the exact source projects needed. Add an entire group only when all projects within that scope are genuinely trusted and require access.

## 4. The Allowlist Does Not Replace Triggering User Permissions

There are two independent control layers:

- **Allowlist:** determines which source projects/groups' pipelines can use a job token to request resources from the target project.
- **Triggering user permissions:** determines whether the user who triggered the pipeline has permission to perform the action on the target resource. For private projects or member-only features, this user must be a member with an appropriate role.

Example:

- Project A is already in Project B's allowlist.
- User X runs a pipeline in Project A.
- User X is not a member of Project B.

For private resources or member-only features, even though the allowlist matches, the request is still denied because User X lacks permissions in Project B. Public resources may follow different visibility rules as described later.

If User X is a Reporter in Project B and the job only needs to download an artifact readable by Reporters, the request can succeed. If the job needs to write to the repository, User X must have appropriate write permissions and settings allowing job token pushes must also be enabled.

When troubleshooting permission errors, check the source project, target project, and the identity of the user who triggered the pipeline. Do not check only the allowlist.

## 5. Scoping Endpoint Access with Fine-Grained Permissions

The traditional allowlist determines which projects or groups can access the target project. **Fine-grained permissions** add a REST API endpoint control layer, allowing you to restrict tokens to reading or performing only specific groups of actions.

Fine-grained permissions for CI/CD job tokens:

- Available on GitLab.com, GitLab Self-Managed, and GitLab Dedicated.
- Included in Free, Premium, and Ultimate tiers.
- Introduced as an experiment in GitLab 17.10, moved to beta in 18.0, and Generally Available starting in GitLab 18.3.

To configure, you need the Maintainer or Owner role on the target project and must enable fine-grained permissions for the project:

1. Open **Settings > CI/CD > Job token permissions** on the target project.
2. Enable fine-grained permissions if it is turned off for the project.
3. Under **CI/CD job token allowlist**, select **Add** or open the entry to configure.
4. Choose the source project or group.
5. Select **Fine-grained permissions**.
6. Grant permissions for the required API endpoints.
7. Save the configuration.

Common permissions include:

| Permission | Scope of use |
| --- | --- |
| `READ_REPOSITORIES` | Read repositories, branches, tags, commits, and raw files via supported endpoints. |
| `READ_JOBS` | View jobs and download artifacts via supported endpoints. |
| `READ_PACKAGES` | Read packages and download package files. |
| `READ_MERGE_REQUESTS` | Read merge requests and notes. |
| `READ_PIPELINES` | Read pipeline information and bridge jobs. |
| `READ_RELEASES` | Read releases and release assets. |
| `READ_ENVIRONMENTS` | Read environments. |
| `READ_DEPLOYMENTS` | Read deployments. |
| `ADMIN_PACKAGES` | Perform package administration actions listed in documentation, such as creating, updating, or deleting packages. |
| `ADMIN_RELEASES` | Create, update, or delete releases and release links via supported endpoints. |

Permission names and endpoint lists may change across GitLab versions. Consult the official endpoint list before granting permissions.

Example: Project A's pipeline only needs to download artifacts from Project B. A's entry in B's allowlist can be granted `READ_JOBS`. If the job also needs to read repository files, add `READ_REPOSITORIES` if the required endpoint is listed under that permission in the documentation.

Fine-grained permissions apply only to endpoints supported and listed by GitLab. GitLab documentation also maintains a list of endpoints without fine-grained permissions; those endpoints are not restricted by the fine-grained permissions on the entry. Therefore, review that list when designing security boundaries, especially for APIs with write or delete operations.

## 6. Using CI_JOB_TOKEN to Call Another Project's API

When calling the REST API, GitLab recommends passing the token via the `JOB-TOKEN` HTTP header. Do not place the token in the URL query string because URLs can appear in logs or request-tracking systems.

Example: Project A downloads the artifact from job `build` on branch `main` of Project B:

```yaml
download_shared_artifact:
  stage: build
  variables:
    SHARED_PROJECT_ID: "2468"
  script:
    - 'curl --fail --location --header "JOB-TOKEN: $CI_JOB_TOKEN" "$CI_API_V4_URL/projects/$SHARED_PROJECT_ID/jobs/artifacts/main/download?job=build" --output shared-artifacts.zip'
    - unzip shared-artifacts.zip -d shared-artifacts
```

In this example:

- `SHARED_PROJECT_ID` is the target project's ID, defined in appropriate project or group variables.
- `CI_API_V4_URL` is the base URL of the REST API.
- `CI_JOB_TOKEN` is generated specifically for the job.
- The artifact download endpoint must be supported by `CI_JOB_TOKEN`; if the project uses fine-grained permissions, the entry needs the `READ_JOBS` permission.
- The source project must be permitted by the target project's allowlist, and the pipeline triggering user must have permission to download artifacts.

Do not log the token and do not enable shell tracing when handling credentials. If you need to verify the variable, check only whether the token exists without printing its value.

You can use the same authentication pattern with endpoints for reading repository files, merge requests, packages, or releases when those endpoints support `CI_JOB_TOKEN` and the entry holds the proper fine-grained permission.

## 7. Downloading Artifacts with `needs:project`

GitLab supports `needs:project` to download artifacts from a job in another project's pipeline. This keyword fits well when an application depends on artifacts produced by a shared project.

Notable conditions for `needs:project`:

- Available on GitLab Premium and Ultimate.
- Downloads artifacts from up to 5 jobs in other pipelines.
- Requires specifying the project path, job, ref, and `artifacts: true`.
- Retrieves artifacts from the most recent successful run of the specified job on that ref.
- Does not wait for an actively running pipeline on that ref to finish.
- The user running the pipeline needs at least the Reporter role on the target project/group, or the target project/group must have appropriate public visibility.
- When using `CI_JOB_TOKEN` to download artifacts from another project, the source project must be in the target project's allowlist.

Example:

```yaml
use_shared_assets:
  stage: build
  needs:
    - project: platform/shared-assets
      job: publish-assets
      ref: main
      artifacts: true
  script:
    - ls -lah
    - ./scripts/build-application.sh
```

GitLab downloads the artifacts of the `publish-assets` job from the latest successful run on branch `main` of `platform/shared-assets` before the current job's script runs.

Because `needs:project` does not wait for an active upstream pipeline, an application could download an older successful artifact while a new build is still in progress. If your workflow requires the exact artifact of a specific version, use immutable refs/tags or explicit versioning and ensure the publishing job finishes before downloading.

Do not use `needs:project` in the same job as `trigger`. Do not download artifacts from `parallel` jobs this way; check keyword limitations before designing dependencies.

## 8. Accessing Another Repository and Git Clone

A job may need to clone another private repository, such as a project holding deployment scripts or shared configurations. GitLab supports HTTPS authentication using username `gitlab-ci-token` and password `CI_JOB_TOKEN`.

Example:

```yaml
fetch_shared_config:
  stage: prepare
  script:
    - 'git clone "https://gitlab-ci-token:$CI_JOB_TOKEN@gitlab.example.com/platform/shared-config.git"'
    - 'test -f shared-config/deploy/base.yml'
```

Project `apps/storefront` must be in the allowlist of `platform/shared-config`. The job's triggering user must have permission to read the target repository. If using fine-grained permissions for the REST API, note that Git clone operations and REST endpoints may follow different permission rules; check GitLab's specific support rather than inferring clone permissions from an API scope alone.

Do not enable `set -x`, do not print URLs containing the token, and do not save the token into persistent configuration files. Use appropriately isolated Runners, especially when jobs process untrusted source code. Even a short-lived token can be stolen if the Runner or job process is compromised.

## 9. Public and Internal Projects

Some resources of public or internal projects can be accessed using `CI_JOB_TOKEN` from projects not on the allowlist, depending on feature visibility and user permissions.

Relevant resources may include:

- Repository.
- Job artifacts.
- Container registry.
- Package registry.
- Releases.
- Deployments and environments.

The target project can restrict certain features so they are visible only to project members under **Settings > General > Visibility, project features, permissions**. Artifact download permissions follow CI/CD visibility settings.

For internal projects, if the job's triggering user is an external user, the token can access the resource only if that user is a member of the internal project. Adding the source project to the allowlist does not waive this membership requirement.

For private projects, both the allowlist and corresponding membership permissions are typically required. Verify the visibility of each resource, because viewing permissions for repositories, artifacts, packages, and releases can be configured independently.

## 10. Allowing Job Tokens to Push to Another Repository

Normally, `CI_JOB_TOKEN` is used for read operations and selected GitLab-permitted APIs. GitLab now supports an advanced configuration allowing job tokens from allowlisted projects to push commits to a target project's repository.

The **Allow cross-project Git push requests from allowlisted projects** feature reached Generally Available in GitLab 19.1. This is an advanced feature, so verify your instance version before using it.

To push from Project A to Project B, all of the following conditions must be met:

1. Project B enables **Allow Git push requests to the repository**.
2. Project B enables **Allow cross-project Git push requests from allowlisted projects**.
3. Project B's job token allowlist is enabled.
4. Project A or a group containing A is in B's allowlist.
5. If the entry uses fine-grained permissions, the **Read and write for Repositories** permission must be granted; or the entry uses default permissions.
6. The user triggering the pipeline in Project A has at least the Developer role on Project B.

Once configured, the job can use Git over HTTPS to push with username `gitlab-ci-token` and password `CI_JOB_TOKEN`, following GitLab's documentation. One important detail: when a push succeeds using a job token, GitLab does not trigger a new pipeline in the target project.

Do not enable cross-project push on a project configured as a pull mirror, especially when pipelines run on mirror updates. The upstream repository owner could attempt to abuse a pipeline token to push commits into the mirrored project.

If you only need to download configurations or artifacts, do not enable push permissions. Grant write access only when a workflow truly needs to update the target repository, such as GitOps or automated version file updates.

## 11. Monitoring and Auditing Access

GitLab provides the **Job token authentication log** under Job token permissions so the target project can monitor which other projects have used `CI_JOB_TOKEN` to authenticate with it.

How to view it:

1. Open the target project.
2. Select **Settings > CI/CD**.
3. Expand **Job token permissions**.
4. Locate **Authentication log**.
5. Review the list of authenticated projects or download the CSV for deeper analysis.

The authentication log was introduced in GitLab 17.6. The UI displays up to 100 events; you can download the CSV to see the full list when there are more events. A new authentication event can take up to about 5 minutes to appear.

Use the log to:

- Confirm that the source project actually accessed the target project.
- Detect projects that no longer need access yet are still using tokens.
- Verify behavior after modifying the allowlist or fine-grained permissions.
- Support investigations when unexpected access occurs.

Review the allowlist periodically. When a project moves groups, is decommissioned, or changes roles, update the corresponding entry to avoid retaining permissions longer than necessary.

## 12. Common Cross-Project Access Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| API returns 401 or 403 | Token expired, triggering user lacks permission, or source project is not allowlisted | Verify the job is running, the target project's allowlist, and the triggering user's permissions. |
| Source project is in allowlist but still denied | Allowlist does not grant membership or action permissions | Add the triggering user to the target project with an appropriate role. |
| Artifact download denied | Job token lacks permission to read artifacts or visibility is restricted | Check CI/CD visibility, Reporter role or higher if using `needs:project`, and `READ_JOBS` if fine-grained permissions are enabled. |
| Private repository clone fails | Source project is not in target project's allowlist or user lacks read permission | Check the allowlist direction and repository read permissions. |
| API endpoint does not work despite fine-grained permission | Endpoint is not supported by `CI_JOB_TOKEN` or wrong permission was granted | Consult the endpoint and permission name table in the fine-grained permissions documentation. |
| Token stops working after job finishes | `CI_JOB_TOKEN` expires with the job lifecycle | Issue the request inside a new job; do not save tokens for reuse. |
| A new project in a group unexpectedly gains access | A group entry covers all subgroups and new projects within that scope | Narrow the allowlist to individual projects if you do not want to grant access to the whole group. |
| Cross-project push is denied | Missing one of the two push settings, allowlist entry, or Developer role for the triggering user | Verify all cross-project push prerequisites on the target project. |
| Events do not appear immediately in Authentication log | The log has an update delay | Wait up to around 5 minutes and check again or download the CSV. |

## 13. End-to-End Example: Application Fetching Artifacts from a Library Project

A team maintains two projects:

- `apps/storefront`: builds and tests the application.
- `platform/shared-assets`: produces an artifact containing shared configuration files and schemas.

The storefront pipeline needs to download the `publish-assets` artifact from branch `main` of `shared-assets`.

**Step 1 – Configure the target project**

In `platform/shared-assets`, a user with Maintainer or Owner permissions:

- Opens **Settings > CI/CD > Job token permissions**.
- Adds `apps/storefront` to the CI/CD job token allowlist.
- If fine-grained permissions are enabled, grants `READ_JOBS` to the storefront entry.
- Confirms that users triggering storefront pipelines hold the Reporter role or higher in `shared-assets`.

**Step 2 – Create the artifact download job**

In storefront's `.gitlab-ci.yml`:

```yaml
stages:
  - prepare
  - build

download_shared_assets:
  stage: prepare
  needs:
    - project: platform/shared-assets
      job: publish-assets
      ref: main
      artifacts: true
  script:
    - 'test -d shared-config'
    - 'find shared-config -maxdepth 2 -type f'
  artifacts:
    paths:
      - shared-config/
    expire_in: 1 hour

build_storefront:
  stage: build
  needs:
    - job: download_shared_assets
      artifacts: true
  script:
    - ./scripts/build.sh
```

In this example, the `download_shared_assets` job downloads artifacts from the latest successful run of `publish-assets` on branch `main`. The `build_storefront` job receives the downloaded artifacts within the current pipeline.

Because `needs:project` does not wait for an active upstream pipeline, the team must ensure the desired artifacts have been published before storefront starts. If artifacts must match a release version, use stable tags/refs rather than relying on a continuously changing branch.

**Step 3 – Verify and audit**

After the pipeline runs:

- Inspect job logs to confirm the artifacts were downloaded.
- Confirm the pipeline user has appropriate permissions in the target project.
- Open the Authentication log of `shared-assets` to verify `storefront` used `CI_JOB_TOKEN`.
- If the job gets a `403`, check the allowlist, Reporter role, and the `READ_JOBS` fine-grained permission.
- If no artifacts are found, confirm the `publish-assets` job succeeded on the declared ref.

## 14. Pre-Enablement Checklist for Cross-Project Access

- [ ] Identify the source project generating `CI_JOB_TOKEN` and the target project hosting the resource.
- [ ] Configure the allowlist on the target project, adding the exact source project or group.
- [ ] Evaluate the blast radius if adding a group, as entries cover subgroups and future projects in that group.
- [ ] Confirm the pipeline triggering user is a member of the target project.
- [ ] Confirm the triggering user's role is sufficient to perform the required action.
- [ ] Confirm the endpoint or feature supports `CI_JOB_TOKEN`.
- [ ] Enable fine-grained permissions and grant only required endpoints where appropriate.
- [ ] Check endpoints without fine-grained permissions before relying on them as a security boundary.
- [ ] Never pass tokens in URL query strings, print tokens to logs, or use tokens after a job ends.
- [ ] Verify visibility settings for the project and features such as artifacts, packages, or repositories.
- [ ] Enable cross-project Git push only when genuinely required and all version, setting, allowlist, and user permission requirements are met.
- [ ] Do not enable cross-project push for pull mirror projects.
- [ ] Review the Authentication log and audit the allowlist periodically.

## 15. References

- [CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/) — token lifecycle, access permissions, allowlist, Git clone, REST API, cross-project push, and authentication log.
- [Fine-grained permissions for CI/CD job tokens](https://docs.gitlab.com/ci/jobs/fine_grained_permissions/) — how to grant endpoint-level permissions and the list of supported APIs.
- [CI/CD YAML syntax reference — needs:project](https://docs.gitlab.com/ci/yaml/) — downloading artifacts from another project, tiers, limits, and pipeline user permissions.
- [Troubleshooting job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts_troubleshooting/) — checking permissions and allowlists when cross-project artifact downloads fail.
- [CI/CD job token scope API](https://docs.gitlab.com/api/project_job_token_scopes/) — managing scopes and allowlists via API.
