# Least Privilege for Publishing and Deployment

In GitLab CI/CD, a pipeline may build software packages, push images to a container registry, publish packages, or deploy applications to staging and production. Each action requires an identity with appropriate permissions. If every job shares one broad administrative token, a bug in a script or a pipeline from an untrusted source can leak the credential and compromise multiple systems.

**Least privilege** means each job receives only the exact permissions, exact resources, and exact duration needed to complete its work. A build job does not need production deployment rights; an image-publishing job does not need permission to edit project settings; a staging deployment job does not need production credentials. Separating identities by purpose limits blast radius and simplifies auditing and permission revocation.

## 1. Start from the Required Action

Before creating a token or granting permissions, identify precisely what the job needs to do and which resources it must access.

| Task | Resources to access | Minimum permissions to consider |
|---|---|---|
| Build and run tests | Repository, dependency registry, job artifacts | Read source and dependencies; write the pipeline's own artifacts if needed. |
| Publish container image | Target project's container registry | Push images only to the permitted repository and tags. |
| Publish package | Project or group package registry | Write packages within the exact scope; read only required dependencies. |
| Deploy staging | Staging cluster or platform | Update the application within designated staging namespaces/resources. |
| Deploy production | Production cluster or platform | Update only the exact production workload; permissions separately protected and controlled. |
| Administer GitLab project | Project API or settings | Grant only to genuinely required admin tasks; never give this to ordinary build jobs. |

Do not start by asking "which token has broad enough permissions to make the command work?" Start from the specific API, registry, namespace, or environment the job needs to access. Then pick the identity with the narrowest permissions on that resource.

## 2. Separating Identities by Pipeline Role

A release workflow typically has at least three job groups:

1. **Build and test**: read source code, download dependencies, produce artifacts. This group usually needs no credentials for registry writes or deployments.
2. **Publish**: take verified outputs and push images/packages to a registry. This group needs write permissions for the exact target registry.
3. **Deploy**: take the published version and deploy it to an environment. This group needs an identity permitted to update that exact environment, with staging and production privileges kept separate.

```mermaid
flowchart TD
    SRC["Repository and commit"] --> BUILD["Build / Test job<br/>Read source, create artifacts"]
    BUILD --> ART["Artifact or package"]
    ART --> PUB["Publish job<br/>Write only to target registry"]
    PUB --> IMG["Versioned image/package"]
    IMG --> STG["Deploy staging<br/>Staging identity"]
    IMG --> GATE["Protected environment<br/>Deploy permission / approval"]
    GATE --> PROD["Deploy production<br/>Production identity"]
```

Each job group should have its own credentials. A leaked publish token should allow writing only to the designated registry; it should never grant permission to delete projects or deploy to production. Production credentials should also never appear in build, test, or merge request pipelines.

If staging and production share a cluster, still separate their service accounts, namespaces, and RBAC permissions. If the two environments live in different cloud accounts or clusters, use two separate identities accordingly.

## 3. Choosing the Right Credential Type

GitLab and external systems provide multiple identity types. Each fits different scopes and lifecycles.

| Mechanism | Appropriate when | Permission considerations |
|---|---|---|
| `CI_JOB_TOKEN` | Job accesses supported GitLab resources within the job/pipeline scope. | Token exists during the job; permissions depend on project, endpoint, triggering user, and allowlist for cross-project access. |
| Deploy token | Read/write repositories, registries, or package registries within supported scopes. | Create dedicated tokens per project/group and enable only required scopes. |
| Project access token | Automation needs a bot identity bound to one project and corresponding API/repository scopes. | Can become overly permissive if wrong role/scope is picked; set expiration and revoke when unused. |
| Group access token | Automation needs access across multiple projects in a group. | Broader scope than a project token; use only when centralized management is truly required. |
| Personal access token | Special tasks tied to a personal account when no better option exists. | Depends on user identity and can be long-lived; avoid using in shared pipelines. |
| OIDC ID token | Job needs to authenticate with cloud or external services supporting workload identity federation. | Issues short-lived tokens; recipient's trust policy must constrain project, ref, environment, and audience. |
| Target platform service account | Job needs to act inside Kubernetes or a deployment platform. | Grant least privilege on required namespaces/resources; do not use cluster-admin accounts for every job. |

No single token type fits every operation. If you only need to push an image to the current project's registry, check whether a job token or GitLab-provided registry credentials work before creating an access token with broad API scopes. When deploying to cloud, OIDC federation usually eliminates storing long-lived cloud access keys in GitLab.

## 4. Using `CI_JOB_TOKEN` Within Its Proper Scope

`CI_JOB_TOKEN` is a short-lived token issued by GitLab for each job. It is generated when the job runs and expires once the job finishes. It can access certain supported GitLab resources, such as repositories, package registries, container registries, or specific API endpoints, depending on GitLab features and settings.

Limitations to understand:

- The token is not equivalent to a personal access token and does not carry all of a user's API permissions.
- Access depends on supported endpoints, the pipeline triggering user's permissions, and the target project's settings.
- When a job in Project A accesses Project B, Project B may need to add Project A to its job token allowlist and allow the corresponding access type.
- Some registry or package write operations may require enabling corresponding permissions in project settings and also depend on the GitLab version.
- Do not pass `CI_JOB_TOKEN` outside the job or store it in artifacts, caches, or logs.

Example of logging into the current project's container registry using GitLab-provided job credentials:

```yaml
publish_image:
  stage: publish
  script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
```

This example assumes the runner has the Docker CLI and an appropriate Docker daemon, the project has container registry enabled, and the job is permitted to push to the registry. Do not print tokens or passwords to logs. For actions beyond job token capabilities, choose another specifically scoped credential rather than trying to widen job token privileges uncontrollably.

## 5. Deploy Tokens and Access Tokens: Scoping and Lifecycle

Deploy tokens fit automation against repositories, container registries, or package registries. When creating a token, enable only the required scopes. For instance, a job that only pulls images needs registry read access; a job publishing images needs registry write access at the publishing target.

Project/group access tokens fit scenarios requiring a bot identity for API or repository actions unsupported by job tokens. When creating one, pick the lowest role, narrowest scope, and shortest lifetime suited to the workflow. Never grant `api` just because a single command needs a read endpoint; look for narrower scopes like `read_api` or specialized scopes where supported.

Token management practices:

- Create dedicated tokens for each purpose, project, and environment.
- Name tokens to describe the job or system using them.
- Set expiration dates and schedule replacements ahead of expiration.
- Never share a developer's personal token for production pipelines.
- Revoke tokens promptly when a job, project, or integration no longer needs them.
- Document owners, scopes, storage locations, and rotation procedures.

If a token needs permissions across multiple projects, verify that group scope is truly needed. A token usable across many projects is operationally convenient, yet it expands the blast radius if leaked.

## 6. Using OIDC to Deploy Without Long-Lived Cloud Keys

When a cloud provider or target platform supports OpenID Connect (OIDC) workload identity federation, a GitLab job can obtain an ID token and exchange it for short-lived credentials. The target system verifies the token's signature, issuer, audience, and claims before granting access.

Example declaring an ID token in a job:

```yaml
deploy_staging:
  stage: deploy
  image: registry.example.com/ci/cloud-cli:stable
  environment:
    name: staging
  id_tokens:
    CLOUD_ID_TOKEN:
      aud: https://identity.example.com
  script:
    - cloud-cli auth federated --token "$CLOUD_ID_TOKEN" --role "$STAGING_DEPLOY_ROLE"
    - cloud-cli deploy --environment staging --artifact "$PACKAGE_URI"
```

The CLI name, endpoint, and auth command in this example are placeholders to replace with your cloud provider's syntax. `aud` must match the audience configured on the recipient. The `STAGING_DEPLOY_ROLE` variable is only a role identifier, not a secret; the cloud-side trust policy must check claims to accept tokens only from allowed projects, refs, and environments.

### Constraining trust policies

Do not verify merely that a token came from GitLab. Cloud trust policies should constrain at minimum:

- Issuer matching the exact trusted GitLab instance.
- Audience matching the intended authentication service.
- Exact project or namespace.
- Permitted branch/tag or ref type, preferring protected refs.
- Exact deployment environment, such as `staging` or `production`.
- Protected status of the ref/environment if that claim is issued and the target platform supports checking it.

Separate staging and production roles. A staging job's token must never be able to assume the production role simply by editing a variable in YAML. Production role assumption conditions must be locked down in the cloud trust policy and paired with GitLab protected environments.

OIDC tokens are short-lived, yet they remain active credentials while valid. Do not print them, store them in artifacts/caches, or pass them to jobs that do not need them.

## 7. Protecting Branches, Tags, and Sensitive Variables

Even a narrowly scoped credential can leak if provided to pipelines running untrusted source code. Combine credential permissions with execution-source protection policies.

### Protected branches and protected tags

Protected branches/tags restrict who can push, merge, or create release refs per project policy. This forms the foundation for protecting pipelines with publish or deploy rights. Release jobs should run only on protected branches/tags, with matching rule checks.

Example allowing a deploy job only on protected refs:

```yaml
deploy_production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_TAG'
      when: manual
    - when: never
  script:
    - ./ci/deploy-production.sh
```

Rules select pipelines/jobs by context. They do not replace GitLab's protected tag settings, tag creator permissions, or production environment permissions. Configure both sides to secure the release path.

### Protected and environment-scoped variables

Variables holding credentials should be declared in CI/CD settings, marked masked and protected when appropriate, and restricted by environment scope. For example, `STAGING_DEPLOY_TOKEN` has scope `staging`, while `PRODUCTION_DEPLOY_TOKEN` has scope `production`.

Protected variables are injected only in protected ref contexts per GitLab rules. Environment scope restricts which jobs receive the variable by environment name. Verify both conditions: a job might run on the right branch yet omit the matching environment, or vice versa.

Masking lowers the chance of literal values appearing in logs; it does not prevent scripts receiving the variable from reading and exfiltrating it. Never run untrusted code in jobs holding sensitive credentials, even if the variables are marked masked.

## 8. Protected Environments and Deployment Permissions

GitLab environments describe where an application is deployed, such as `staging` or `production`. Protected environments let you restrict who is allowed to deploy to that environment. This is a vital authorization layer for production.

In `.gitlab-ci.yml`, the job declares the environment:

```yaml
deploy_production:
  stage: deploy
  environment:
    name: production
    url: https://app.example.com
  resource_group: production
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_TAG'
      when: manual
    - when: never
  script:
    - ./ci/deploy-production.sh
```

Administrators then configure `production` as a protected environment in GitLab and choose which groups/users are allowed to deploy according to organizational policy. If the workflow requires sign-off, configure deployment approvals or matching approval steps as supported by your GitLab version and tier.

`when: manual` only creates a manual execution step; by itself it does not prove the person clicking has production rights. Deployment authority must be enforced via protected environments and user permissions. `resource_group` serializes jobs deploying to the same resource to avoid concurrent deployments; it is not an authorization mechanism.

## 9. Limiting Runner and Untrusted Job Privileges

Runners are also part of the security boundary. Sharing a single runner across untrusted merge request jobs and production release jobs increases risk if workloads have broad host, network, or credential access.

Recommended practices:

- Use protected runners for jobs allowed to run only on protected branches/tags.
- Separate runners or runner pools between trusted and untrusted workloads as needed.
- Never mount the Docker socket, cloud config files, or host credentials into jobs that do not need those privileges.
- Restrict network egress and internal access according to job needs.
- Use controlled CI images and pin versions.
- Avoid privileged mode unless technically justified and evaluated.
- Never supply production secrets to pipelines from forks or untrusted merge requests.

A job might land on an appropriate runner yet still be denied credentials if ref/environment protections are not satisfied. Design multiple independent layers of defense: pipeline source, protected refs, runners, secret variables, registry/cloud permissions, and protected environments.

## 10. Example: Separating Publish and Deploy Privileges

The following example illustrates three stages. Build produces artifacts; publish pushes an image to the project's registry; staging deploy uses its own role. The production job uses a protected environment and its own ID token.

```yaml
stages:
  - build
  - publish
  - deploy

build_app:
  stage: build
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

publish_image:
  stage: publish
  image: docker:27-cli
  needs:
    - job: build_app
      artifacts: true
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "$DOCKER_TLS_CERTDIR/client"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

deploy_staging:
  stage: deploy
  image: registry.example.com/ci/cloud-cli:stable
  environment:
    name: staging
  id_tokens:
    CLOUD_ID_TOKEN:
      aud: https://identity.example.com
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - cloud-cli auth federated --token "$CLOUD_ID_TOKEN" --role "$STAGING_DEPLOY_ROLE"
    - cloud-cli deploy --environment staging --image "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

deploy_production:
  stage: deploy
  image: registry.example.com/ci/cloud-cli:stable
  environment:
    name: production
    url: https://app.example.com
  resource_group: production
  id_tokens:
    CLOUD_ID_TOKEN:
      aud: https://identity.example.com
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_TAG'
      when: manual
    - when: never
  script:
    - cloud-cli auth federated --token "$CLOUD_ID_TOKEN" --role "$PRODUCTION_DEPLOY_ROLE"
    - cloud-cli deploy --environment production --image "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
```

This is a structural example that should be adjusted for your actual runners, cloud provider, and registry. The Docker-in-Docker example assumes the runner is configured with privileged mode and a shared volume for client TLS certificates at `/certs/client`; this is an elevated capability that should be restricted to trusted runners/jobs. Do not enable privileged mode by default if another architecture meets your needs. The `cloud-cli` command is a placeholder. Staging/production roles must be constrained by separate cloud-side trust policies; the production environment must be marked protected in GitLab.

Privilege layers in this example:

1. `build_app` only reads source/dependencies and creates artifacts, receiving no deploy credentials.
2. `publish_image` uses job credentials to write images to the project's registry; rules restrict it to protected refs. Ensure job token/registry permissions and runners are configured properly.
3. `deploy_staging` receives an ID token with the matching audience and is granted only the staging role by the cloud provider.
4. `deploy_production` appears only on protected tags, targets the `production` environment, runs manually, and assumes the production role via a separate trust policy.
5. `resource_group` serializes production deployments, preventing two jobs from updating the same environment concurrently.

In production environments, configure protected runners, protected tags, protected environments, authorized deployer lists, OIDC trust policies, and registry access in GitLab/cloud settings. YAML alone cannot replace authorization settings across these systems.

## 11. Artifacts, Caches, and Logs Also Need Protection

Access control is not limited to tokens. Artifacts, caches, and logs can hold configuration files, deployment metadata, or sensitive data.

- Store only required files in artifacts; avoid placing `.env`, private keys, kubeconfig, or credentials in uploaded directories.
- Restrict artifact download permissions per GitLab settings and retain them only as long as necessary.
- Never store tokens in caches; caches can be shared or restored across pipelines depending on keys and runner policies.
- Never print environment variables or command lines containing secrets into logs.
- Keep build artifacts separate from secret data; deploy jobs fetch their own credentials at runtime.
- Use immutable image/package digests or tags to deploy the exact verified content that was published.

If an artifact contains sensitive files, fix the artifact source and audit access immediately; deleting files from the workspace does not automatically revoke already-uploaded artifact copies.

## 12. Monitoring, Rotating, and Revoking Permissions

Least privilege must be maintained throughout the integration lifecycle:

1. Track which token/role is used by which job, project, and environment.
2. Monitor usage, expiration schedules, and credential owners.
3. Rotate tokens periodically or when staff, runners, projects, or target systems change.
4. Immediately revoke credentials that are no longer needed or show signs of exposure.
5. Review audit events, deployment history, and target system logs to verify who published or deployed which version.
6. Periodically audit over-privileged permissions, unused tokens, and service accounts with overly broad roles.

When an incident occurs, revoke or disable affected credentials first, then identify which jobs, pipelines, artifacts, and target resources could have been accessed. For OIDC, check trust policies and cloud-side session/role revocation capabilities; for long-lived tokens, revoke them at the issuer.

## 13. Common Misconceptions

- **Using one personal access token for every job**: privileges are tied to a user and are usually broader than individual jobs need; pick job tokens, deploy tokens, bot access tokens, or OIDC per task.
- **Assuming `CI_JOB_TOKEN` has full API access**: the token reaches only supported endpoints/resources and is constrained by project settings, allowlists, and triggering user rights.
- **Sharing credentials between staging and production**: separate roles/tokens, namespaces, and protected environments per environment.
- **Assuming `when: manual` suffices to protect production**: you still need protected environments and user deploy permissions; manual only controls job triggering.
- **Assuming protected variables are safe from all scripts**: jobs receiving the variable can still read and exfiltrate its value; never grant them to untrusted pipelines.
- **Treating `resource_group` as authorization**: it only coordinates sequential execution and does not control who is allowed to deploy.
- **Storing credentials in dotenv/artifacts/caches**: these mechanisms are for passing or reusing build data, not secret storage.
- **Restricting permissions only inside `.gitlab-ci.yml`**: you must also configure protected refs, runners, environments, registries, RBAC, and trust policies on target systems.

## 14. Key Takeaways

Least privilege begins by splitting build, publish, and deploy into jobs with distinct identities. Use job tokens for supported GitLab resources; deploy tokens or access tokens with narrow scopes when needed; OIDC for short-lived cloud authentication; and least-privilege RBAC service accounts for Kubernetes. Pair credentials with protected branches/tags, protected variables, protected runners, and protected environments. Never store secrets in artifacts, caches, or logs; periodically audit, rotate, and revoke permissions. That way, each job can affect only the resources it requires, and a failure or compromise in one step does not escalate into control over the entire release pipeline.
