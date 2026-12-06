# Insufficient Permissions When Accessing a Repository, Registry, or Another Project

In a GitLab CI/CD pipeline, a job may succeed in its initial steps yet fail when cloning source code from another project, pulling or pushing images to Container Registry, calling APIs, or downloading artifacts. Common errors include `401 Unauthorized`, `403 Forbidden`, `repository not found`, `HTTP Basic: Access denied`, or `denied: requested access to the resource`.

These errors usually occur because the job uses an identity or credential lacking appropriate permissions for the target resource. To resolve them properly, identify which token the job is using, whom the token represents, which project is being accessed, and whether the operation is a read or write. This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, focusing on operating pipelines declared in `.gitlab-ci.yml`, managing secrets, and handling access control so build, test, packaging, and deployment workflows run securely.

## Objectives

After this lesson, learners can:

- Distinguish the pipeline-triggering identity from the credentials used by scripts.
- Diagnose permission errors when accessing repositories, Container Registry, APIs, or another project's resources.
- Configure permissions for `CI_JOB_TOKEN`, deploy tokens, and project access tokens according to the principle of least privilege.
- Recognize the impact of protected branches, protected tags, protected environments, and pipelines from forks or merge requests.
- Verify permissions without exposing tokens in logs.

## Understanding Where a Job's Permissions Come From

A job does not automatically inherit all permissions of the project containing the pipeline. GitLab enforces access control based on several factors: the user who triggered the pipeline, the credential used, that credential's permissions, the target project's configuration, and the resource type being accessed.

### Pipeline-triggering identity

`CI_JOB_TOKEN` is generated uniquely by GitLab for each job. The token is short-lived and works only with supported GitLab endpoints or operations. Its permissions are influenced by the user who triggered the pipeline. Consequently, the exact same `.gitlab-ci.yml` can succeed when triggered by a member with sufficient permissions, yet fail when triggered by a user with lower permissions.

Identify the pipeline source before changing configuration:

- Push pipelines are typically tied to the user who pushed.
- Scheduled pipelines use permissions tied to the schedule owner.
- Pipelines triggered via trigger tokens or API are influenced by the owner of the triggering credential.
- Manual jobs and retried jobs still belong to the existing pipeline; clicking retry does not automatically grant extra permissions to the job token.

When investigating, check who triggered the pipeline on the pipeline details page and check that user's membership on the target project. Do not check only the role of whoever is viewing the page or whoever authored the YAML file.

### Common credential types

| Credential | Appropriate usage scope | What to check |
|---|---|---|
| `CI_JOB_TOKEN` | Job accessing supported GitLab resources, especially artifacts, allowed APIs, and repositories or registries when policy allows | Job lifetime, supported endpoints, triggering user's permissions, and target project's job token allowlist |
| `CI_REGISTRY_USER` and `CI_REGISTRY_PASSWORD` | Logging into the Container Registry of the project running the pipeline | Correct registry host and image path; password is valid only during the job |
| Deploy token | Accessing repositories or registries per granted scopes, commonly for machine integrations with a project or group | Scopes such as `read_repository`, `read_registry`, `write_registry`; expiration date and owning project/group |
| Project access token or group access token | Calling APIs or performing Git/registry actions per bot user's scopes and role | Scopes, minimum role, expiration date, and secret storage location |
| Personal access token (PAT) | Special cases requiring a human user identity with no narrower option | Token is tied to a personal account, often broadly scoped, and prone to breakage when account status changes |
| Deploy key | Accessing Git over SSH from a machine or automated system | Whether the project added the public key, and whether the key is read-only or write-enabled |

Variable name or token type does not guarantee permission by itself. For instance, `CI_JOB_TOKEN` cannot call every API endpoint like an access token with `api` scope; a valid token can still be rejected if the endpoint does not support job tokens or the target project has not allowed the source project.

## General Diagnostic Workflow

Follow these steps in order. Each step narrows down the cause before changing permissions.

1. **Identify the failing operation.** Is the job cloning/fetching a repository, pulling an image, pushing an image, calling an API, downloading artifacts, or deploying to an environment? Record the target project, resource path, and read vs. write action.
2. **Identify the actual credential.** Inspect the script, referenced CI/CD variables, and runner config. Do not assume every command in the job uses `CI_JOB_TOKEN`; `docker login`, Git HTTPS, and `curl` may use different credentials.
3. **Identify who triggered the pipeline.** Check the user, pipeline source, and that user's permissions on the target project.
4. **Check the target project's policies.** Inspect membership, role, visibility, job token allowlist, registry permissions, and branch, tag, or environment protection rules.
5. **Match permissions against the operation.** Read access does not equal write access. Repository access also does not automatically grant permission to call every API or deploy to production.
6. **Retest in the exact context.** Verify using the same pipeline type, branch/tag, and expected identity. A successful test from a personal machine does not prove the CI job has the same permissions.

### Reading error messages

| Symptom | Likely causes | What to check |
|---|---|---|
| `401 Unauthorized` or `HTTP Basic: Access denied` | Missing credential, wrong/expired token, username mismatched with token type, or token rejected for auth method | Token type, username, whether variables are injected into the job, and token validity |
| `403 Forbidden` or `insufficient_scope` | Authenticated, yet missing role, scope, operation permission, or blocked by project policy | Role on target project, token scopes, allowlist, and protection rules |
| `404 Not Found` or `repository not found` | Wrong namespace/path, project does not exist, or GitLab hides private resources from unauthorized identities | URL, project ID, and read permissions of the active identity |
| `denied: requested access to the resource` | Credential lacks pull/push permission or image path belongs to a registry the token cannot access | Registry host, image-owning project, registry permissions, and pull/push direction |
| `manifest unknown` | Usually the requested image or tag does not exist | Image name, tag, and prior build/push results; do not rush to grant broader permissions |
| Job fails before the first `script` line runs | Runner cannot pull the job environment image or cannot fetch source code | Job preparation log, runner image authentication config, and repository fetch permissions |

HTTP status codes are only initial clues. Private projects may return `404` to avoid disclosing resources to unauthorized identities. Combine error codes with GitLab Runner logs and target project settings.

## Accessing Another Project's Repository

### Using `CI_JOB_TOKEN` when appropriate

If a job in project A needs to read project B's repository, check settings on **target project B** first. Under Settings → CI/CD, locate Job token permissions (or equivalent name depending on GitLab version). Add project A or the group containing A to the list of authorized projects/groups (the job token allowlist) if policy requires it.

The allowlist specifies which source projects may use job tokens to request resources. It does not automatically add the pipeline initiator as a member of project B and does not elevate their role. The initiator must still hold the required permissions on the target resource; the endpoint or operation must also be within GitLab's supported scope for job tokens.

For example, a job needing to clone a shared library:

```yaml
stages:
  - prepare

fetch_shared_library:
  stage: prepare
  image: alpine/git:latest
  script:
    - git clone --depth 1 "https://gitlab-ci-token:${CI_JOB_TOKEN}@${CI_SERVER_HOST}/platform/shared-library.git" shared-library
```

In this example, `platform/shared-library` is the target project. Replace it with the actual namespace and project. The target project must permit the source project per job token policy; the pipeline initiator must have repository read permission. Do not enable shell tracing or print the expanded URL to logs. GitLab usually masks masked variables, yet you should never rely on log masking to protect a secret that was printed out.

You can test ref readability using `git ls-remote` with the same URL and credential in a controlled test job. If the command fails, re-check namespace, allowlist, membership, and pipeline identity before creating new tokens.

### Choosing another credential when job tokens fall short

If an integration requires stable repository read access or cannot use a job token, consider a deploy token with the `read_repository` scope. Store username and token as CI/CD variables; set `Masked` and `Protected` when matching the branch/tag model running the job. For Git write operations, use a credential with repository write scope and a bot user holding the required role, such as a project access token with `write_repository` if supported by instance features and policy.

Deploy keys suit Git access over SSH from a machine or automated system. Enable write permissions only when the pipeline genuinely needs to push. If only reading source code, keep the key read-only. For new integrations, avoid personal PATs with broad scopes when project or group access tokens can better restrict permissions and lifecycles.

## Accessing Container Registry

### Logging into the project's own registry

GitLab provides built-in variables for the Container Registry of the project running the pipeline. `CI_REGISTRY` is the registry address, `CI_REGISTRY_IMAGE` is the project's image path, and `CI_REGISTRY_USER` and `CI_REGISTRY_PASSWORD` authenticate for the current job.

Example logging in, building, and pushing an image:

```yaml
build_image:
  stage: build
  script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
```

The runner needs a Docker daemon or compatible image-building mechanism. The example illustrates authentication and image paths; Docker-in-Docker, BuildKit, or runner executor settings must fit the actual infrastructure. Use `--password-stdin` to avoid exposing passwords in process arguments or command logs.

If login succeeds yet push is rejected, check the project owning `CI_REGISTRY_IMAGE`, write permissions of the job identity, and the project's Container Registry status. If pull fails, check image path, tag, and read permissions.

### Pulling images from another project's registry

When project A needs to pull a private image from project B's registry, verify project A is authorized via job token settings on project B and the initiator holds an appropriate role. For some integrations, a deploy token with `read_registry` scope is a clearer choice. Example using a deploy token stored in two CI/CD variables:

```yaml
pull_shared_image:
  stage: prepare
  script:
    - printf '%s' "$SHARED_REGISTRY_PASSWORD" | docker login "$SHARED_REGISTRY_HOST" --username "$SHARED_REGISTRY_USER" --password-stdin
    - docker pull "$SHARED_REGISTRY_IMAGE:stable"
```

`SHARED_REGISTRY_PASSWORD`, `SHARED_REGISTRY_USER`, `SHARED_REGISTRY_HOST`, and `SHARED_REGISTRY_IMAGE` must be declared in the appropriate project or group. The token should have only registry-read scope and be supplied only to trusted pipelines.

A special case is when a job uses a private image in the `image:` field of `.gitlab-ci.yml`. The Runner must pull that image before running `script`, so a `docker login` command inside `script` cannot supply credentials for pulling that image. Configure image authentication on the runner or via `DOCKER_AUTH_CONFIG` supported by GitLab Runner, while limiting credential storage and usage scope.

## Accessing APIs, Artifacts, and Deployment Resources

`CI_JOB_TOKEN` is accepted only on API endpoints permitted by GitLab. For job-token-enabled endpoints, use the authentication mechanism specified by the endpoint documentation, typically the `JOB-TOKEN` header. Do not arbitrarily substitute `PRIVATE-TOKEN` or `Authorization: Bearer` and conclude the token is broken.

When downloading artifacts from another project, verify the artifact download endpoint supports job tokens, the source project is in the target project's allowlist, and the initiator has permission to access artifacts. If broader API access is needed, consider a project/group access token with the minimal scope needed for the task. Do not grant `api` scope just to solve a single read action if the endpoint can be accessed with a job token or a narrower scope.

Deployment permissions also have their own control layer. A user may be able to read the repository and push images yet still be blocked from deploying to production because the environment is protected or permits only certain roles/groups to deploy. Check Protected environments, deployment approvals, and rules tied to branches/tags. Do not solve a deploy error by removing production protection if the cause is merely that the pipeline runs under an unauthorized identity.

## Branches, Tags, and Merge Request or Fork Pipelines

Protected branches and protected tags can restrict who may push, merge, or create releases. Repository read access does not imply permission to write to a protected branch. When a job needs to push commits or create tags, match the bot/user role against the allowed-to-push list and target branch/tag rules.

Protected CI/CD variables are supplied only in ref contexts satisfying protection conditions. Thus, a token variable can exist in project settings yet be absent in a job running on an unprotected branch. Check the protected status of the branch/tag and the variable's Protected attribute. Also check the variable's environment scope if the variable applies only to a specific environment.

Pipelines from forks must be treated as contexts with a different trust level. Jobs running in a fork normally lack default access to the upstream project's secrets and private resources. Never pass production secrets or upstream write tokens to pipelines from untrusted code. If a pipeline must run in the upstream project, only authorized maintainers should trigger it after reviewing the changes and understanding what code will execute.

## Protecting Credentials During Investigation

CI logs are typically readable by many project members. Therefore, all diagnostic actions must avoid writing credentials to logs.

- Never use `echo "$TOKEN"`, `printenv`, `env`, or enable `set -x` in jobs holding secrets.
- Avoid `curl -v` when requests carry authentication headers; verbose mode can print headers.
- Use `--password-stdin` for `docker login` and avoid passing passwords directly on the command line.
- Mark sensitive variables Masked; enable Protected only when pipelines needing the secret run on protected refs and the release design permits it.
- Restrict environment scope, project/group scope, and token permissions to actual needs.
- Set expiration dates, rotate tokens periodically, and revoke tokens when owners or usage purposes change.
- If a token has appeared in logs, artifacts, or commits, treat it as compromised: revoke or rotate it immediately, then audit storage locations and related usage. Deleting log lines does not replace revoking the credential.

## Illustrative Scenario: Pipeline Cannot Clone a Shared Library

Project `apps/web` has a job cloning `platform/shared-library`. The pipeline fails with `HTTP Basic: Access denied`, whereas the same URL clones cleanly from a developer's machine.

Follow these steps in order:

1. Confirm the clone command in the job uses `CI_JOB_TOKEN`, not mistakenly using an expired token variable or mismatched username.
2. Identify who triggered the pipeline and check whether that user has read permission on `platform/shared-library`.
3. Open Job token permissions in `platform/shared-library`; check whether `apps/web` or its parent group is in the allowlist per policy.
4. Confirm repository cloning is supported by job tokens on your GitLab version.
5. Rerun a controlled test job using the same pipeline type and branch. If it still fails, inspect exact namespace/path and source-fetch logs.

If only the allowlist entry is missing, add the exact source project to the allowlist. If the initiator lacks read access to the target project, grant minimal membership/role per governance procedures. If an initiator-independent credential is needed, create a read-only repository deploy token, store it in protected CI/CD variables, and limit which pipelines can use it. After fixing, verify the job can read only the intended project.

## Checklist Before Concluding the Fix

- [ ] Identified the exact target project, resource, and read/write operation.
- [ ] Identified who triggered the pipeline and which credential the job actually uses.
- [ ] Credential is valid, of the right type, and holds required scopes.
- [ ] Target project permits access from the source project via job token if using `CI_JOB_TOKEN`.
- [ ] Pipeline initiator or bot user has the appropriate role on the target project.
- [ ] Checked protected branches/tags, protected variables, and protected environments if the failure occurred in those contexts.
- [ ] Registry host, project path, image name, and tag are exact.
- [ ] No tokens or passwords were written to logs, artifacts, or the repository.
- [ ] Pipeline was rerun in the right context and holds only the minimum required permissions.

A permission issue is resolved only when the pipeline succeeds in its real usage context, credentials are properly scoped, and logs do not expose secrets. Granting broader permissions may get a job passing yet increases risk to repositories, registries, and release environments; document the justification for any granted permissions and who is responsible for reviewing them when needs change.
