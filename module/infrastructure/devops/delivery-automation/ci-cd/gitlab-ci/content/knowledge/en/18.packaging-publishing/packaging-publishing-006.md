# Logging In to GitLab Container Registry Using Automation Identities

When a pipeline packages an application into a container image, the job must authenticate with the **GitLab Container Registry** before pulling base images, pushing new images, or pulling images for testing and deployment. Using a personal account for automation ties the pipeline to an individual employee, makes scoping revocation difficult, and risks disruption when that person changes roles or leaves the team.

GitLab provides multiple automation identities. For jobs running directly inside GitLab CI/CD, the most convenient option is usually the job-scoped **CI_REGISTRY_USER** and **CI_REGISTRY_PASSWORD**. For external build machines or systems that need registry access independent of a job's lifecycle, you can use a **Deploy Token** or **Project Access Token** with least privilege. This lesson covers choosing an identity, logging in with the Docker CLI, controlling push/pull permissions, and protecting credentials.

## 1. Key Components to Know Before Logging In

GitLab Container Registry stores images by namespace and project. When a project enables the Container Registry, GitLab supplies built-in CI/CD variables:

| Variable | Meaning |
|---|---|
| **CI_REGISTRY** | Container Registry server address, optionally including a port. This is the value passed to the login command. |
| **CI_REGISTRY_IMAGE** | Registry path tied to the current project. Used as the prefix for the image repository. |
| **CI_REGISTRY_USER** | Automatically generated job-specific username with read and write access to the project's registry. |
| **CI_REGISTRY_PASSWORD** | Automatically generated password for the job-specific username. Valid for the job's lifecycle. |
| **CI_JOB_TOKEN** | Token for the current job; has pull and push permissions on the registry of the project running the job. |

Distinguish the login host from the image path:

~~~text
Registry host:  registry.example.com
Project image:  registry.example.com/platform/payments-api
Image tag:      registry.example.com/platform/payments-api:commit-sha
~~~

The **docker login** command takes the registry's hostname and port, not the namespace/project path or tag. After logging in, Docker uses the full image path in build, pull, or push commands.

On GitLab.com, the registry address is provided by GitLab in **CI_REGISTRY**. On GitLab Self-Managed, the hostname and port depend on the instance configuration. Use the predefined variable rather than manually constructing the URL to avoid wrong ports or domains.

## 2. Choosing the Right Automation Identity

Each credential type suits a different lifecycle and scope:

| Identity | Suitable Use Case | Permissions Required to Pull/Push |
|---|---|---|
| **CI_REGISTRY_USER / CI_REGISTRY_PASSWORD** | Build or test jobs running within the same GitLab project. | Job-scoped username has read and write access to the running project's registry. |
| **CI_JOB_TOKEN** | Jobs authenticating to their own project's registry; can be used for some cross-project access via allowlist. | Pull and push on the running project's registry; access to other projects is governed by the allowlist and triggerer's permissions. |
| **Project Deploy Token** | External build machines or automation needing registry access for a single project. | **read_registry** to pull; both **read_registry** and **write_registry** to push. |
| **Group Deploy Token** | Automation needing registry access across multiple projects in the same group. | Select corresponding scopes; broader scope than a project token. |
| **Project/Group Access Token** | Automation needing a bot identity tied to a project or group and potentially additional API access beyond the registry. | **read_registry** to pull; both **read_registry** and **write_registry** to push, plus a project role with sufficient permissions. |
| **Personal Access Token (PAT)** | Special cases requiring a token bound to a user account. | **read_registry** to pull; both **read_registry** and **write_registry** to push. Should not be used as the default automation credential. |

For GitLab CI/CD jobs building images for their own project, using `CI_REGISTRY_USER` and `CI_REGISTRY_PASSWORD` is usually the simplest option. Credentials are generated per job, grant read/write access to that project's registry, and avoid creating long-lived tokens in Settings.

For systems outside GitLab, a Deploy Token is generally preferable to a PAT because it is not tied to an individual's account. If automation requires API permissions beyond the registry, consider a Project Access Token with role and scopes limited strictly to what is needed.

Fine-grained personal access tokens currently support read access to Container Repositories, but do not support pushing images. When pushing with a token, use a token type that supports the **read_registry** and **write_registry** scopes.

## 3. Logging In Within GitLab CI/CD Using Job-Scoped Credentials

GitLab automatically provides **CI_REGISTRY_USER** and **CI_REGISTRY_PASSWORD** when the Container Registry is enabled. Use **--password-stdin** to pass the password via standard input instead of placing it in command-line arguments.

~~~yaml
build_container:
  stage: package
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
  script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker build --pull --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
~~~

The job performs three steps:

1. Logs in to the registry host using the job's own username and password.
2. Builds the image from the Dockerfile and tags it with the commit SHA.
3. Pushes the image to the project's repository.

**CI_REGISTRY_PASSWORD** is generated automatically and valid only for the duration of the job. Do not copy this value into project variables, config files, or artifacts for reuse in later runs. Each job needing credentials receives its own authentication credentials.

This example uses Docker-in-Docker (DinD), so the Runner must be configured to support DinD and **privileged** mode. If your organization does not permit privileged Runners, use another platform-supported image build method—such as rootless BuildKit or Buildah—and supply registry credentials via that tool's corresponding mechanism.

In a job that only needs to pull images from the current project, you can also use `CI_JOB_TOKEN`:

~~~sh
printf '%s' "$CI_JOB_TOKEN" | docker login "$CI_REGISTRY" --username gitlab-ci-token --password-stdin
docker pull "$CI_REGISTRY_IMAGE:stable"
~~~

GitLab also supports using **CI_REGISTRY_USER** as the username with **CI_JOB_TOKEN** as the password. Pick a pair matching GitLab documentation and keep it consistent across the job.

## 4. Logging In with a Deploy Token for Standalone Automation

A Deploy Token is suitable when external build machines, deployment servers, or jobs need credentials that persist across runs. The token has its own username and password independent of any employee's account.

### Creating a Project Deploy Token

1. Open the project containing the target Container Registry.
2. Go to **Settings > Repository**.
3. Expand **Deploy tokens**.
4. Select **Add token** and give it a recognizable name, such as **image-publisher-ci**.
5. Set an expiration date aligned with your credential rotation cycle.
6. Select scopes as needed:
   - Pull images only: **read_registry**.
   - Push images: **read_registry** and **write_registry**.
7. Create the token and save the username/password directly in a secret manager. GitLab displays the token value only upon creation; after leaving or reloading the page, you cannot view it again.

A project-level Deploy Token only grants access within that project. A Group Deploy Token applies to projects within the group; use group scope only when multiple projects genuinely need shared credentials.

### Storing Credentials in CI/CD Variables

If a GitLab job needs to use a Deploy Token, create two CI/CD variables:

| Key | Value |
|---|---|
| **REGISTRY_USER** | Deploy Token username |
| **REGISTRY_PASSWORD** | Deploy Token password/token |

Set the password variable to **Masked** (or **Masked and hidden** if supported by your instance), enable **Protected** if only pipelines from protected branches/tags should push, and choose an appropriate environment scope. Do not commit values to the repository.

Logging in:

~~~yaml
pull_private_image:
  stage: test
  image: docker:27.5.1-cli
  script:
    - printf '%s' "$REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$REGISTRY_USER" --password-stdin
    - docker pull "$CI_REGISTRY_IMAGE:stable"
~~~

For build machines outside GitLab, use the same command with the registry host, username, and password retrieved from that system's secret manager. Never write tokens directly into scripts, Dockerfiles, or command history.

### Using the Special Name gitlab-deploy-token

If you create a Deploy Token named exactly **gitlab-deploy-token**, GitLab automatically exposes two variables to CI/CD jobs:

- **CI_DEPLOY_USER**: the Deploy Token's username.
- **CI_DEPLOY_PASSWORD**: the Deploy Token's password.

Example:

~~~sh
printf '%s' "$CI_DEPLOY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_DEPLOY_USER" --password-stdin
~~~

If this token is created at the group level, GitLab exposes those two variables to direct child projects of that group. Do not assume they automatically appear in projects nested in deeper subgroups.

Deploy Tokens do not have an expiration date by default unless set by the creator. Set an expiry, track rotation schedules, and revoke tokens when automation is retired. GitLab can send notifications prior to expiration when the corresponding notification feature is enabled on the instance.

## 5. Project Access Tokens and Group Access Tokens

Project Access Tokens and Group Access Tokens create bot identities bound to a project or group. They are useful when automation needs registry access alongside other GitLab API operations. Each token has a role and scopes; both factors determine effective permissions.

To use a token with the registry:

| Requirement | Scope |
|---|---|
| Pull images | **read_registry** |
| Push images | **read_registry** and **write_registry** |

Beyond scopes, the bot user must hold a role with sufficient permissions in the target project. For example, if a token has write scope but the bot lacks push permission due to its role or repository protection rules, the operation is still rejected.

General procedure:

1. Create a Project Access Token under **Settings > Access tokens** of the target project, or a Group Access Token in group settings.
2. Select the minimum role that covers the required operations.
3. Select the necessary registry scopes.
4. Set an expiration date and store the token in a secret manager.
5. Use the bot/token username as the Docker username and the access token value as the password.

~~~sh
printf '%s' "$PROJECT_REGISTRY_TOKEN" | docker login "$REGISTRY_HOST" --username "$PROJECT_BOT_USERNAME" --password-stdin
docker pull "$IMAGE_REFERENCE"
~~~

The exact username depends on the bot identity generated by GitLab. Use the username shown in the token details or instance documentation—do not guess it from the project name.

Group Access Tokens have a broader reach than project tokens. If only one project needs to push images, a Project Access Token or Project Deploy Token limits the blast radius if credentials leak. Token policies and group token availability may depend on the GitLab tier and instance configuration.

## 6. Accessing Another Project's Registry

A job may need to pull base images or shared images stored in another project. When using `CI_JOB_TOKEN`, the target project controls cross-project access through the **CI/CD job token allowlist**.

Example:

~~~text
Project A: shared-base-images
  - Contains shared base images
  - Target project to protect
  - Allowlist permits Project B access

Project B: payments-api
  - Runs pipeline
  - Uses CI_JOB_TOKEN to pull images from Project A
~~~

To permit this access direction, open the target project **shared-base-images**, go to **Settings > CI/CD > Job token permissions**, and add the source project **payments-api** to the allowlist. The user triggering the pipeline must still have appropriate permissions on the target project; the allowlist does not automatically grant user roles.

`CI_JOB_TOKEN` has read and write permissions on the registry of the project running the job. The allowlist governs tokens from other projects accessing the target project's resources. For pushing images to another project's registry, create a Deploy Token or Project Access Token directly in the target project with appropriate write scope and role, then store the credentials securely in the source project.

Do not place a group-level Deploy Token into multiple projects if only one project needs access. When credentials are shared across locations, maintain a clear owner, list of consuming projects, and revocation schedule.

## 7. Tagging Images and Restricting Jobs with Push Permissions

Successful login does not mean a job should push images from every pipeline. A merge request from untrusted code could modify a Dockerfile or script to read credentials and exfiltrate them. Restrict publish jobs to trusted branches/tags.

Example publishing only from the default branch or protected tags:

~~~yaml
publish_image:
  stage: package
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker build --pull --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
~~~

Tagging by **CI_COMMIT_SHA** accurately identifies which commit produced the image and prevents concurrent pipelines from overwriting a shared tag. When tagging by branch, use **CI_COMMIT_REF_SLUG** because raw branch names may contain slashes, which Docker image tags disallow.

Do not build directly into the **latest** tag in concurrent jobs. You can attach release tags after tests succeed, ideally in a release job restricted to protected branches or tags. Enable **protected container repositories/tags** if the project needs to control who can push or overwrite release paths/tags.

## 8. Protecting Docker Client Credentials

After logging in, the Docker client stores credentials in its configuration, typically `config.json` under the Docker directory of the account running the job. Without a credential helper, credentials in this file are Base64-encoded, not securely encrypted. Therefore, limit the file's lifetime and read permissions.

You can use a dedicated config directory per job and delete it when the job exits:

~~~yaml
script:
  - |
    set -eu
    export DOCKER_CONFIG="$CI_PROJECT_DIR/.docker"
    mkdir -p "$DOCKER_CONFIG"
    trap 'docker logout "$CI_REGISTRY" >/dev/null 2>&1 || true; rm -rf "$DOCKER_CONFIG"' EXIT
    printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    docker build --pull --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
~~~

The **docker logout** command clears saved credentials on the client; it does not revoke Deploy Tokens or Access Tokens in GitLab. Deleting the configuration directory prevents credentials from lingering in the Runner workspace after the job finishes. Never include the **.docker/** directory in caches or artifacts.

Additional protection practices:

- Never pass passwords directly on the command line using **-p** or **--password**.
- Never print tokens using **echo**, **printenv**, **env**, or enable shell tracing while handling credentials.
- Use masked and protected CI/CD variables for long-lived tokens; restrict environment scopes where appropriate.
- Never expose push variables to pipelines running code from forks or untrusted merge requests.
- Use dedicated Runners or isolated execution environments for jobs with push permissions.
- Avoid shell executors on machines shared across projects; avoid privileged Docker on reusable Runners without adequate isolation controls.
- Rotate or revoke credentials immediately if exposure is suspected.

Masking reduces the chance of raw values appearing in logs, but it does not stop a malicious script from reading a variable and sending it externally. Permission to edit pipelines and trigger jobs can effectively mean ability to use credentials granted to those jobs.

## 9. Login Credential Expiry vs. Registry Token Lifetime

Distinguish initial credentials from the authentication token issued to the Docker client by the Container Registry:

1. Docker sends the username/password or credential token to GitLab's authentication service.
2. GitLab verifies the identity, scopes, and permissions.
3. Docker receives a Registry JWT/bearer token for the authorized action such as pull or push.
4. Docker presents this token when communicating with the Registry.

Registry JWTs default to **5 minutes on GitLab Self-Managed** and **15 minutes on GitLab.com**. This lifetime is distinct from the expiration date of a Deploy Token or Access Token. A large image can take a long time to upload; if the Registry token expires before the push finishes, Docker may report **unauthorized: authentication required**. On Self-Managed instances, administrators can consider increasing the token duration per operational guidelines and security review.

If large image pushes frequently fail midway, inspect upload duration, network connectivity, proxies, and Registry JWT lifetime. Do not immediately create new long-lived tokens, as the failure may stem from the bearer token lifetime issued after login.

## 10. Troubleshooting Login and Push/Pull Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| **unauthorized: authentication required** on login | Wrong username/password, expired token, or missing token scope. | Verify exact registry host, username, expiry, and scopes. Use **--password-stdin**. |
| **401 UNAUTHORIZED** on pull or push | Invalid credentials or expired Registry JWT. | Re-authenticate inside the job, check the underlying token, and retry; for large images, review Registry JWT duration. |
| **403 DENIED / access forbidden** | Valid credentials but insufficient role or scope. | Check project permissions, token scopes, and user or bot push/pull rights. |
| **Pushing to protected repository path forbidden** | Path or tag blocked by Container Registry protection rules. | Inspect protected container repositories/tags and the pushing identity's permissions. |
| **no basic auth credentials** | Docker client has no credentials for the exact hostname/port. | Log in to the exact **CI_REGISTRY** value; do not log in to a different hostname than the image path. |
| Cross-project pull denied | Source project not in target project's allowlist or triggerer lacks permission. | Check Job token permissions on the target project and the triggerer's role. |
| **access forbidden** occurs only through proxy | Reverse proxy or load balancer strips the **Authorization** header before forwarding to the auth endpoint. | Check proxy configuration so auth headers are forwarded to GitLab. |
| **UNSUPPORTED / 404** on authentication | Misconfigured Registry token service or Registry address. | Check hostname, port, token realm, and instance Container Registry settings. |

When investigating, record the project, registry host, token type, scopes, role, job ID, error code, and timestamp. Never attach tokens, Docker config files, or logs containing credentials to tickets.

## 11. Hands-On Lab

Create a test project with Container Registry enabled and a Runner capable of running the Docker CLI. Complete these tasks:

1. Create an image build job that logs in using **CI_REGISTRY_USER** and **CI_REGISTRY_PASSWORD**.
2. Build an image tagged with the commit SHA, push it to **CI_REGISTRY_IMAGE**, and confirm it appears under **Deploy > Container Registry**.
3. Create another job using **CI_JOB_TOKEN** to pull the project's own image.
4. Create a Project Deploy Token with only **read_registry**, test pulling an image, and verify that pushing is rejected.
5. Create a second Deploy Token with both **read_registry** and **write_registry**, and test pushing an image in the test project.
6. Add a source project to the target project's allowlist and verify cross-project image pulling via `CI_JOB_TOKEN`.
7. Restrict the publish job to run only on the default branch or protected tags; verify the job does not run on untrusted merge requests.
8. Inspect Docker config after the job, confirming the temporary credential directory was deleted and does not appear in artifacts/caches.
9. Revoke the test tokens and confirm revoked credentials can no longer log in.

## 12. Self-Check

- [ ] I can distinguish **CI_REGISTRY**, **CI_REGISTRY_IMAGE**, **CI_REGISTRY_USER**, and **CI_REGISTRY_PASSWORD**.
- [ ] I know when to use job-scoped credentials versus a Deploy Token or Project Access Token.
- [ ] I know **read_registry** is used for pulling and pushing requires both **read_registry** and **write_registry**.
- [ ] I understand that bot/user roles and registry protection rules still govern effective permissions.
- [ ] I log in using **docker login --password-stdin** and target the exact registry host.
- [ ] I know **gitlab-deploy-token** can automatically populate **CI_DEPLOY_USER** and **CI_DEPLOY_PASSWORD**.
- [ ] I understand how the `CI_JOB_TOKEN` allowlist controls cross-project registry access.
- [ ] I restrict push jobs to trusted branches/tags and use traceable image tags.
- [ ] I never store Docker credentials in artifacts, caches, or the repository.
- [ ] I distinguish initial credential expiry from the post-login Registry JWT lifetime.

## References

- [GitLab Docs: Authenticate with the container registry](https://docs.gitlab.com/user/packages/container_registry/authenticate_with_container_registry/)
- [GitLab Docs: Build and push container images](https://docs.gitlab.com/user/packages/container_registry/build_and_push_images/)
- [GitLab Docs: Deploy tokens](https://docs.gitlab.com/user/project/deploy_tokens/)
- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: Access token scopes](https://docs.gitlab.com/security/tokens/access_token_scopes/)
