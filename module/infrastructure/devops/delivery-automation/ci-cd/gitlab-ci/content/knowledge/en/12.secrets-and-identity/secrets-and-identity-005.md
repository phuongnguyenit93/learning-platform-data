# Distinguishing Job Tokens, Deploy Tokens, Project Tokens, and Personal Tokens

GitLab provides multiple token types for CI/CD jobs, deployment systems, and users to authenticate when accessing repositories, registries, or APIs. These tokens differ in the identity they represent, resource scope, granted permissions, and lifecycle. Choosing the right token type ensures pipelines have sufficient permissions to operate while reducing the impact if a single credential is exposed across multiple projects or accounts.

This lesson belongs to the **Secrets and Identity** chapter of the **Hands-on GitLab CI/CD Pipeline Design with .gitlab-ci.yml** module. Learners will distinguish `CI_JOB_TOKEN`, deploy tokens, project access tokens, and personal access tokens; understand the relationship between roles and scopes; choose tokens by task; and securely store, rotate, and revoke tokens across build, test, packaging, and deployment workflows.

## 1. Who or What Does a Token Represent?

A token is a credential used instead of sending an account password on every access request. However, tokens differ in more than just their character strings. What matters is **what identity the token represents** and **what it is permitted to do**.

Four common token types in GitLab:

- **Job token (`CI_JOB_TOKEN`):** a short-lived token issued by GitLab for a running job. It represents the job's context and can access only the resources, APIs, or projects permitted by GitLab.
- **Deploy token:** a credential intended for deployments or machine-to-machine integrations, scoped to a project or group. It has its own username and token value, along with scopes such as reading repositories, registries, or package registries.
- **Project access token:** a token bound to a project, created by GitLab alongside a bot user that holds permissions in that project. The token has a role and scopes selected at creation time.
- **Personal access token (PAT):** a token bound to a GitLab user. It uses the permissions that user holds across projects, constrained by the API scopes allowed for the token.

In casual conversation, "project token" usually refers to a **Project Access Token**. Use the full name when communicating to distinguish it from a deploy token, which can also be created at the project level.

## 2. Quick Comparison Table

| Criterion | Job token | Deploy token | Project access token | Personal access token |
|---|---|---|---|---|
| Represented identity | Current CI/CD job | A deployment identity not tied to an individual user | Project bot user | GitLab user |
| Scope/Boundary | Job and GitLab-permitted resources | Project or group where the token was created | Project | Projects the user has access to |
| Lifecycle | Short-lived, tied to job runtime | Expiring or non-expiring depending on creation settings and policy | Expiring; managed at the project level | Expiring; managed per user account |
| Permissions | GitLab-supported job token permission set; further restrictable per project | Read/write scopes for repository, registry, or package registry | Bot user's role combined with token scopes | User's permissions combined with token scopes |
| API | Only endpoints supported for job tokens | Not used as a general GitLab API authentication token | Can call APIs according to scopes and role | Can call APIs according to scopes and user permissions |
| Best suited for | Short-lived CI/CD tasks, permitted cross-project exchange | Pulling/pushing images or packages, reading repositories for deployment systems | Automation needing APIs and an isolated project identity | Personal tasks or integrations needing to act under a user's identity |
| Primary risk | Granting overly broad cross-project access or letting untrusted code use the token | Granting write scopes or reusing one token across too many places | Bot user having too high a role or a long-lived token | Token can access many projects matching the user's privileges |

No single token type fits every task. For example, a job that only needs to download a package from another project usually does not need a personal token with access to every project owned by the token creator.

## 3. Job Token: `CI_JOB_TOKEN`

GitLab automatically creates the predefined variable `CI_JOB_TOKEN` when a job starts. The job uses this token to access certain GitLab resources within supported boundaries. The token is valid only during the job's lifecycle and is revoked after the job ends.

A job token inherits access tied to the user who triggered the pipeline, but it can access fewer resources than a personal access token. Therefore, a user having permissions in a project does not mean that user's job token can call every API endpoint.

Key points for job tokens:

- No need to create manually under **Settings > CI/CD > Variables**.
- No need to store a long-lived token value in the repository.
- Access is limited to features and endpoints where GitLab supports job tokens.
- Accessing another project may require the target project to add the source project to its job token allowlist and configure corresponding permissions.
- The triggering user's permissions and the project's protection settings still affect which resources the job is permitted to use.

### Using a job token in a job

Example of calling an API endpoint that supports job tokens:

```yaml
list_project_releases:
  image: curlimages/curl:8.12.1
  script:
    - |
      curl --fail --silent --show-error \
        --header "JOB-TOKEN: $CI_JOB_TOKEN" \
        "$CI_API_V4_URL/projects/$CI_PROJECT_ID/releases"
```

The `JOB-TOKEN` header is how you pass the token to GitLab API endpoints that accept job tokens. The example above calls `GET /projects/:id/releases`, a supported Releases API endpoint. Not every endpoint supports this token type. Check the endpoint documentation before using it; if an endpoint does not support job tokens, choose a token type suited to the task and limit its permissions.

### Accessing another project

A common scenario is an application project needing to read a repository or package from an internal library project. A source project's job token does not automatically have access to all other projects.

The typical workflow includes:

1. Identify the project running the job (source project).
2. Identify the project hosting the repository or package (target project).
3. In the target project, configure the job token allowlist to allow the source project or group.
4. Grant necessary permissions to the pipeline triggering user according to the target project's policy.
5. Call only endpoints or resources supported for job tokens.

The allowlist specifies which projects are allowed to request access with a job token. It does not turn a job token into an all-powerful token; endpoints and user permissions are still enforced.

### When should you use it?

Use `CI_JOB_TOKEN` when a task originates inside a pipeline and GitLab supports that exact operation. It is usually the right choice for reading packages, accessing artifacts, or interacting with other projects via allowlists.

Do not save `CI_JOB_TOKEN` into a long-lived variable for use outside the job. If an external system needs stable credentials across multiple runs, create an appropriate dedicated identity instead of trying to extend a job token's lifecycle.

## 4. Deploy Token: Credentials for Integrations and Deployments

Deploy tokens are designed for automated systems or tasks that need to authenticate with GitLab without using a specific user's identity. The token has its own username and secret value. It can be created at the project or group scope, depending on sharing needs.

Common scopes:

| Scope | Primary permission |
|---|---|
| `read_repository` | Read repository via Git over HTTPS |
| `read_registry` | Pull images from the Container Registry |
| `write_registry` | Push images to the Container Registry; deploy tokens require both `read_registry` and `write_registry` scopes to push images |
| `read_package_registry` | Download packages from the Package Registry |
| `write_package_registry` | Publish packages to the Package Registry |

A deploy token does not grant permission to call the GitLab API like a project access token or PAT. It is suited to the protocols and resources supported by deploy token scopes.

### Example: logging into the Container Registry

Suppose a project created a deploy token with the `read_registry` scope, storing its username and token in the CI/CD variables `DEPLOY_USER` and `DEPLOY_TOKEN`:

```yaml
pull_base_image:
  image: docker:27-cli
  script:
    - echo "$DEPLOY_TOKEN" | docker login "$CI_REGISTRY" --username "$DEPLOY_USER" --password-stdin
    - docker pull "$CI_REGISTRY_IMAGE/base:stable"
```

The `--password-stdin` flag avoids placing the token directly in command-line arguments. Do not print variable values to logs. If a job needs to push images, the deploy token must have the appropriate write scope; grant write permissions only to jobs that actually need to publish images.

The Runner in this example must have access to a Docker daemon that the Docker CLI can connect to, such as a properly configured Docker executor or Docker-in-Docker according to your organization's policy.

### When should you use it?

A deploy token is suitable when a deployment server, runner, or external system needs to fetch repositories, images, or packages under a defined set of permissions. For example:

- A staging server that only needs to pull released images.
- An external build system that needs to read internal packages.
- A project needing to provide read-only repository access to a synchronization tool.

Do not choose a deploy token if the task needs to call project administration APIs or interact with GitLab resources outside the supported scopes.

## 5. Project Access Token: A Bot Identity for a Single Project

A project access token is created within a project and tied to a bot user managed by GitLab. The bot user has a selected role in the project; the token has scopes specifying which capabilities it is allowed to use.

This creates two permission layers:

- **Role:** the permission level of the bot user in the project, such as Guest, Reporter, Developer, or Maintainer, depending on the task and policy.
- **Scope:** the functional areas the token is allowed to use, such as `read_api`, `api`, `read_repository`, `write_repository`, `read_registry`, or `write_registry` where supported by the token type and version.

Effective permissions are the intersection of the bot user's role and the token's scopes. Broad scopes do not automatically elevate the bot user's role; a high role does not grant scopes that were not selected on the token.

### Example: calling the API with a project access token

Suppose a project created a token with the `read_api` scope and an appropriate role, storing its value in the `PROJECT_ACCESS_TOKEN` variable:

```yaml
read_project_metadata:
  image: curlimages/curl:8.12.1
  script:
    - |
      curl --fail --silent --show-error \
        --header "PRIVATE-TOKEN: $PROJECT_ACCESS_TOKEN" \
        "$CI_API_V4_URL/projects/$CI_PROJECT_ID"
```

Project access tokens generally fit project-owned automation: bots that update metadata or create/manage resources within a project's scope according to the granted API scopes and role.

### When should you use it?

Use a project access token when automation requires:

- A stable bot identity not tied to a specific employee.
- Calling the GitLab API with appropriate scopes.
- Performing actions within a specific project.
- Ability to manage, rotate, and revoke the token within that project as workflows change.

Do not grant the Maintainer role just because a script needs to call a read API. Choose the lowest role sufficient for the task and the narrowest possible scope.

## 6. Personal Access Token: A Token Bound to a User

A personal access token (PAT) is created from an individual GitLab user's account. The token uses that user's permissions across every project the user can access, constrained by the selected scopes.

For example, a script running on a personal workstation that needs to read API data can use a PAT with a read-API scope. However, if the script is shared in pipelines or runs on a team server, a personal PAT can introduce undesirable dependencies:

- When an employee changes roles or leaves the organization, the token's permissions may change or be revoked.
- The token may have access to far more projects than the script needs.
- It is harder to identify which automation is using the token if it is shared.
- Actions may be attributed to an individual's identity, weakening separation of duties.

### Example: calling the API with a PAT

```sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $PERSONAL_ACCESS_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID"
```

The `PRIVATE-TOKEN` header is also used with project access tokens, though the represented identity differs. You cannot tell the token type from the header alone; you must check whether the token was created from a user account or a project.

A PAT with broad scopes like `api` can enable many read/write API operations. Prefer narrower scopes such as `read_api` when only read access is needed. If a PAT is used for Git over HTTPS, choose the corresponding repository scope and grant only the permissions needed for the task.

### When should you use it?

A PAT fits work that genuinely requires a user's identity, such as personal scripts or integrations managed by one person. For long-running automation or workflows operated by multiple team members, consider a project access token or deploy token so identity and scope do not depend on a personal account.

## 7. Role and Scope Are Two Different Concepts

A common design mistake is selecting a broad scope and assuming the token can do everything, or selecting a high role while forgetting the token still needs the corresponding scope.

- **Role** defines the permissions of a member or bot user inside a project/group.
- **Scope** defines which types of operations the token is allowed to perform.
- **Token boundary** defines whether the token is attached to a user, project, group, or job.
- **Allowlists and protection policies** can add extra conditions for certain access types, especially job tokens and protected resources.

For example, a project access token with the Developer role but only the `read_api` scope cannot perform API write operations requiring higher privileges. Conversely, a token with the `api` scope whose bot user only has the Guest role will not gain Maintainer privileges.

For deploy tokens, permissions are not modeled using project member roles like project access tokens. Deploy tokens use dedicated scopes such as reading repositories or registries. For job tokens, permissions are constrained by the set of GitLab-supported features, the triggering user's permissions, and the project's job token configuration.

## 8. Choosing a Token by Task

The table below helps select the right token type before adding variables to a pipeline:

| Task | Usually appropriate choice | Reason |
|---|---|---|
| Job reading supported artifacts or packages in the same project | `CI_JOB_TOKEN` | Short-lived token, no need to store a long-lived secret |
| Job reading resources from another project | `CI_JOB_TOKEN` if endpoint is supported and target project allowlists it; otherwise, choose a narrower token | Cross-project access is controlled |
| Staging server only pulling images | Deploy token with `read_registry` | Dedicated deployment identity, read-only scope |
| External build machine downloading packages | Deploy token with `read_package_registry` | Suited for package registry access |
| Bot needing to call APIs in a single project | Project access token | Bot identity and permissions scoped to the project |
| Personal script needing to call APIs under user permissions | PAT with minimal scope | Actions tied to personal account |
| Pipeline needing to create API resources in the project | Project access token if API requires it; `CI_JOB_TOKEN` if endpoint permits | Avoids relying on personal PATs |

Do not store multiple token types for the same task when a single token type meets the requirement. Every additional secret increases management overhead and potential leak surfaces.

## 9. Storing, Protecting, and Rotating Tokens in CI/CD

Long-lived tokens such as deploy tokens, project access tokens, and PATs must be stored as secrets. Never commit tokens into `.gitlab-ci.yml`, Dockerfiles, scripts, `.env` files, or logs.

In GitLab, variables can be managed under **Settings > CI/CD > Variables**. When creating variables:

- Choose a name indicating purpose, such as `PROJECT_ACCESS_TOKEN`, `DEPLOY_USER`, `DEPLOY_TOKEN`.
- Select Masked or Masked and hidden if appropriate under GitLab's requirements.
- Use Protected if the token should appear only in pipelines running on protected branches or tags.
- Set an Environment scope if the token serves only one environment.
- Choose the right variable type; file-type variables are useful when tools expect a path to a credentials file.
- Restrict who can edit `.gitlab-ci.yml` or modify CI/CD variables, because anyone who can edit a job can write a script to exfiltrate secrets.

Masked variables only obscure certain values in logs according to GitLab's rules; they do not prevent malicious code from reading the variable and sending it to another server. Protected variables also apply only in properly configured protected contexts. Do not treat these two attributes as security boundaries replacing source code and runner controls.

### Rotation and revocation

A token management process should include these steps:

1. Record the owner, purpose, scope, and where the token is used.
2. Set an expiration date based on policy and operational need.
3. Generate a new token with minimal scopes before the old token expires.
4. Update the secret wherever it is used and verify that pipelines or deployment systems work.
5. Revoke the old token after confirming the cutover.
6. Inspect logs, change history, and related jobs if token exposure is suspected.

If a token is exposed, revoke or rotate it immediately, identify which resources the token could access, and check for suspicious activity. Merely deleting the token line from a repository does not invalidate an exposed token.

## 10. Example: Using Multiple Token Types in One Pipeline

A pipeline may need different tokens for different purposes. For instance, a metadata inspection job can use `CI_JOB_TOKEN` if the endpoint is supported; an image-pulling job in a deployment environment might use a deploy token. There is no need to put a personal token into the pipeline when automation can use a project-scoped identity.

```yaml
stages:
  - verify
  - package

list_project_releases:
  stage: verify
  image: curlimages/curl:8.12.1
  script:
    - |
      curl --fail --silent --show-error \
        --header "JOB-TOKEN: $CI_JOB_TOKEN" \
        "$CI_API_V4_URL/projects/$CI_PROJECT_ID/releases"

pull_release_base:
  stage: package
  image: docker:27-cli
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - echo "$DEPLOY_TOKEN" | docker login "$CI_REGISTRY" --username "$DEPLOY_USER" --password-stdin
    - docker pull "$CI_REGISTRY_IMAGE/base:stable"
```

In this example:

- `list_project_releases` uses the job's short-lived token to call a Releases API endpoint supported by `CI_JOB_TOKEN`.
- `pull_release_base` uses a deploy token with the `read_registry` scope.
- `DEPLOY_USER` and `DEPLOY_TOKEN` are stored in GitLab CI/CD Variables with appropriate scope.
- No token is printed directly to logs.

This example illustrates two authentication patterns; verify your image, runner, endpoints, and actual project permissions before use. If a job only needs to pull an image from the same project's registry and GitLab supports job token authentication for that operation, you can use `CI_JOB_TOKEN` instead of a deploy token to avoid managing a long-lived secret.

## 11. Common Misconceptions

- **Using a PAT for all automation.** A PAT carries a user's privileges and may be broader than needed. Prefer job tokens, deploy tokens, or project access tokens where appropriate.
- **Assuming deploy tokens can call all APIs.** Deploy tokens are meant for supported repository, registry, and package registry scopes; they do not replace API tokens.
- **Assuming a project access token is a project's PAT.** A project access token creates a bot user bound to the project; a PAT is bound to a human user.
- **Assuming a broad scope automatically grants high privileges.** Scope and role are two separate layers; a token can perform only operations permitted by both.
- **Storing `CI_JOB_TOKEN` as a long-lived secret.** This token is bound to the job and expires once the job finishes.
- **Assuming job tokens can access all internal projects.** Cross-project access must satisfy the allowlist, user permissions, and endpoint restrictions.
- **Assuming masked variables stop malicious code.** Code running in a job can read secrets provided to it; masking does not stop exfiltration.
- **Failing to revoke the old token after rotation.** The old token can continue working until it expires or is revoked.

When encountering authentication errors, check in order: token type, represented identity, project/group scope, role, scope, expiration, revocation status, allowlist, and whether the endpoint supports that token type. A `401` or `403` error only tells you the request was unauthenticated or unauthorized; verify specific permissions rather than blindly issuing a broader token.

## 12. Hands-On Exercise: Choosing the Right Token for Each Need

Perform this in a test project; do not use production tokens.

**Step 1 — Use a job token.**

Create a job that prints `CI_PIPELINE_SOURCE` and calls a GitLab API endpoint documented as supporting job tokens. Confirm the job does not need a separate token stored in CI/CD Variables.

**Step 2 — Check cross-project permissions.**

Use a job token from a source project to access a test resource in a target project. Test first when the target project has no allowlist entry, then add the source project to the allowlist and grant appropriate permissions. Compare the results.

**Step 3 — Create a read-only deploy token.**

Create a deploy token in the test project with a registry read scope. Save the username and token in CI/CD Variables, then log in and pull a test image. Confirm the token cannot call project administration APIs.

**Step 4 — Create a project access token.**

Create a bot token with the minimum role and API read scope. Call the project metadata read endpoint using the `PRIVATE-TOKEN` header. Try a write operation to observe the permission limit; do not raise the role or scope unless needed for the exercise.

**Step 5 — Compare with a PAT.**

Use a test account with appropriate permissions to create a PAT with an API read scope. Call the same endpoint and compare the identity and project reach against the project access token.

**Step 6 — Practice rotation.**

Create a new token, update the CI/CD variable in the test environment, confirm the job works, and then revoke the old token. Verify the pipeline after the old token is revoked.

Upon completion, you should be able to explain:

1. Why is `CI_JOB_TOKEN` suitable for a short-lived job?
2. Why can a deploy token pull images yet not replace a project access token for calling APIs?
3. How does a project access token differ from a PAT in terms of represented identity?
4. How do role and scope jointly determine effective permissions?
5. When does a job token require the target project to add an allowlist entry?
6. Why does a masked variable not protect a secret from malicious code running in a job?

## 13. Conclusion

`CI_JOB_TOKEN` provides short-lived credentials for a job; deploy tokens serve scoped access to repositories, registries, and packages; project access tokens create a project-bound bot identity for automation to call APIs or operate within granted bounds; PATs are tied to a user account and can inherit that user's broader access.

Choose tokens according to the task, the identity to represent, and the resources to access. Use least-privilege roles and scopes, restrict cross-project access, store long-lived tokens in CI/CD Variables or a secret manager, set expiration dates, and rotate and revoke tokens when no longer needed. This management approach helps GitLab CI/CD pipelines operate with proper permissions while reducing risk when credentials are exposed.

## References

- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: Deploy tokens](https://docs.gitlab.com/user/project/deploy_tokens/)
- [GitLab Docs: Project access tokens](https://docs.gitlab.com/user/project/settings/project_access_tokens/)
- [GitLab Docs: Personal access tokens](https://docs.gitlab.com/user/profile/personal_access_tokens/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
