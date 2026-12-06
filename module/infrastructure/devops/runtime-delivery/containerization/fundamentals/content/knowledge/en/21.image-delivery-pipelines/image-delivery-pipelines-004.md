# Integrating Images into Continuous Integration and Delivery

## Issuing Registry Credentials to Pipelines with Appropriate Permissions and Lifetimes

CI/CD pipelines need to authenticate with container registries to perform operations such as pulling base images, pushing newly built images, reading metadata, or deploying images to target environments. Credentials used by a pipeline must have only the permissions needed for the required repositories, exist only for the duration needed, and be scoped per workload or environment. A single shared registry administrator account across all pipelines creates an overly broad blast radius, makes auditing difficult, and complicates revocation when a runner or job is compromised.

The design principle is **least privilege, short lifetime, scoped identity**: each pipeline has its own identity; permissions cover only pulling or pushing to specific repositories; tokens have short lifetimes matching job duration; and issuance/revocation is managed by a secret system or workload identity. When the registry supports OIDC federation or token exchange, prefer short-lived workload identities over static passwords. If stored tokens are unavoidable, restrict their scope, set expiration dates, rotate them periodically, and protect both storage and transit.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Registry credentials are part of the image delivery path: the pipeline needs push permissions to publish artifacts, while the runtime environment generally only needs pull permissions. Separating these two identities limits the risk if a build job, deploy job, or runtime credential is exposed.

### 1. Identify What Permissions the Pipeline Needs

Before creating credentials, list the registry operations each stage genuinely requires:

| Stage | Registry Operation | Typical Minimum Permission |
|---|---|---|
| Building image from private base image | Pull base image | Read/Pull on the repository containing the base image |
| Building and pushing application image | Push manifests and layers; often requires reading related metadata/tags | Write/Push on target repository; plus Read/Pull if required by the registry for specific actions |
| Scanning image | Pull image or read manifest/layers | Read/Pull on the scanned repository |
| Deploying to servers/clusters | Pull released image | Read/Pull on the deployed repository and tag/digest |
| Promoting image across repositories | Pull source and push destination | Read on source repository, Write on destination repository |
| Deleting tags or artifacts | Delete | Grant only if explicitly required by workflow; typically separated as an admin permission |

Do not assume a pipeline needs Delete, Manage, Owner, or Admin rights simply because it performs builds. For registries supporting repository-level scoping, grant permissions on the exact namespace/repository rather than the entire organization.

A pipeline can use separate credentials per stage. For example, a build job needs to push to a staging repository; a deploy job only needs to pull an approved digest. Sharing one push token across build runners, production hosts, and observability tools expands the blast radius if that token leaks.

### 2. Distinguish Credential Types

Registries and CI platforms may support several authentication methods:

| Type | Characteristics | When Appropriate |
|---|---|---|
| User password | User account password | Avoid for long-term automation; hard to scope per workload |
| Personal access token (PAT) | User-bound token with provider-dependent scope and expiration | Use only when the registry lacks better service identities; requires an owner and revocation process |
| Deploy token / robot account | Machine identity, typically scoped to a repository or project | Suitable for pipelines and runtime pulls if supported by the provider |
| Registry access token | Dedicated pull/push token with scope and TTL | Suitable when short-lived tokens can be issued per job |
| OIDC workload identity | Pipeline obtains an identity token from CI and exchanges it for registry permissions via federation | Preferred when CI and registry support trust/federation |
| Cloud IAM role/service account | Registry access via workload or runner identity | Suitable for registries integrated with cloud IAM systems |

Terminology and scoping capabilities vary across Docker Hub, GitHub Container Registry, GitLab Container Registry, Amazon ECR, Azure Container Registry, Google Artifact Registry, and private registries. Do not assume similarly named tokens across two providers share the same semantics. Review actual permissions, audiences, scopes, TTLs, and revocation behavior for the registry in use.

### 3. Use Machine Identities Instead of Personal Accounts

Pipeline credentials should belong to a workload, project, or service account rather than an individual developer's account. Machine identities help:

- Tie permissions to a clear pipeline or deployment purpose.
- Revoke credentials without affecting an employee's login account.
- Track registry logs by specific principal.
- Isolate development, staging, and production environments.
- Identify a responsible owner when credentials expire or need rotation.

If a registry only offers user-bound PATs, create a dedicated automation account or token with minimal scope and a designated owner. Avoid taking a broadly privileged personal PAT and dropping it into multiple CI repositories.

An identity separation model:

| Identity | Permissions | Usage |
|---|---|---|
| `ci-build-orders` | Pull base images, push `orders` repository | Build pipeline for the `orders` app |
| `ci-scan-orders` | Pull `orders` repository | Image scanning job |
| `deploy-staging-orders` | Pull `orders` repository | Staging runtime |
| `deploy-production-orders` | Pull `orders` repository | Production runtime |

Names above are illustrative. Identities can be consolidated when platforms lack fine-grained separation, provided you clearly understand the permission scope and rationale.

### 4. Prefer OIDC Federation and Short-Lived Tokens

With OIDC federation, the pipeline does not need to store a long-lived registry password. CI supplies an identity token containing claims describing the workload—such as repository/project, branch, environment, workflow, or job. The registry or identity provider verifies the token against a trust policy and issues a short-lived access token with an appropriate scope.

General flow:

~~~text
CI job
  |
  | 1. Request OIDC identity token
  v
CI OIDC issuer
  |
  | 2. Token contains issuer, subject, audience, and claims
  v
Registry / Cloud identity provider
  |
  | 3. Verify trust policy and map principal
  v
Short-lived registry credential
  |
  | 4. Pull or push exact repository within TTL
  v
Container registry
~~~

The trust policy should constrain:

- The exact issuer of the CI platform.
- The audience intended for the registry or identity exchange.
- The subject pointing to the authorized repository/project/workflow.
- Branch, tag, or protected environment if supported by policy.
- Appropriate event types and actors/workflows.
- Repository/namespace and pull/push permissions granted after successful federation.

Do not accept all subjects from the same issuer if only one project needs to push. If a trust policy only checks the issuer without restricting subject/audience, another workload could abuse the trust relationship unexpectedly.

The OIDC identity token and registry access token may be two distinct tokens. The identity token proves workload identity to the identity provider; the access token issued by the registry or IAM system authorizes registry operations. Check the TTL of both and never log either token.

### 5. Choose Credential Lifetimes Matching Job Duration

Tokens should live long enough to complete necessary operations, but no longer than operationally required:

- Short jobs pulling base images and building can use tokens lasting only for the job duration.
- Jobs pushing large images need a TTL with headroom for layer uploads, retries, and manifest publishing.
- Jobs promoting multiple artifacts may need tokens refreshed between batches.
- Runtime pull credentials may need automatic refresh or a credential provider instead of a very long-lived static token.

Do not set TTLs so short that jobs frequently fail mid-upload. Conversely, do not set monthly or yearly TTLs simply to avoid handling refreshes. Base TTLs on job duration distributions, upload times at maximum image size, and expected retry windows.

For instance, if a build job normally finishes in 8 minutes but uploading a large image can take 20 minutes when the registry is slow, the TTL must accommodate actual runtime plus a controlled buffer. This is a directional example; exact values depend on runner speed, layer sizes, registry behavior, and retry mechanics.

If a credential is about to expire:

1. Avoid starting new push operations if TTL cannot be guaranteed.
2. Request a new token via federation or the secret provider.
3. Re-authenticate before the next operation.
4. Never print old or new tokens to logs for diagnostics.
5. If a job cannot refresh, fail safely and retry per policy rather than using expired credentials.

### 6. Store Credentials in the CI Secret Store

If static or deploy tokens are needed, store them in a secret store protected by the CI platform. Each secret should have:

- A clear purpose-oriented name, e.g., `REGISTRY_PUSH_TOKEN`.
- A specific project/environment scope.
- A responsible owner or team.
- Creation date, expiration date, and rotation schedule.
- Repository scope and granted permissions.
- A revocation procedure if leaked or no longer used.

Never store tokens in:

- Source code, Dockerfiles, Compose files, or committed repository variables.
- `.env` files committed to Git.
- Dockerfile build arguments or `ENV` instructions.
- Image layers, labels, or command lines.
- Uncontrolled pipeline artifacts.
- Logs, test reports, caches, or public terminal transcripts.

CI variables marked masked/protected reduce accidental exposure, but they do not make every secret usage safe. Scripts can print decoded values, split tokens to bypass masking, exfiltrate tokens over the network, or write them to artifact files. Secret masking is a supplementary safeguard, not the sole trust boundary.

### 7. Pass Passwords via Stdin Instead of Command-Line Arguments

When using the Docker CLI, pass the token via stdin:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin
~~~

Never pass passwords directly as command-line options, as arguments can leak via process listings, shell history, logs, or monitoring tools. The `--password-stdin` option keeps the token out of Docker CLI command-line arguments. However, the pipeline must still protect the environment/secret store, stdin, process memory, and Docker credential configuration.

When using short-lived tokens via OIDC, fetch the token right before login and avoid persisting it to long-lived files. Unset temporary variables or terminate the job to minimize how long credentials remain in the runner process environment; note that unsetting does not guarantee erasure of copies from memory or already emitted logs.

### 8. Protect Docker Config and Credential Helpers

After logging in, the Docker CLI typically stores authentication info in the Docker config directory. Without a configured credential helper/store, the config file may store a Base64-encoded `auth` field; Base64 is not encryption and does not protect tokens from anyone who can read the file.

Use an OS-native Docker credential helper or credential store where supported. On single-use CI runners, create an isolated config directory per job:

~~~bash
export DOCKER_CONFIG="$(mktemp -d)"
chmod 700 "$DOCKER_CONFIG"

printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin

docker build -t registry.example.com/team/orders:"$IMAGE_TAG" .
docker push registry.example.com/team/orders:"$IMAGE_TAG"

docker logout registry.example.com
rm -rf "$DOCKER_CONFIG"
~~~

The example above assumes a Linux runner with permissions to create temporary directories and securely supplied tokens. If a job is forcefully canceled, logout/cleanup steps may not run; ephemeral runners and platform cleanup help limit exposure. Never share a Docker config directory across jobs or projects with different trust levels.

On Windows runners, creating temporary directories and setting ACLs requires equivalent PowerShell commands. Do not copy Linux shell commands verbatim onto Windows runners.

### 9. Separate Pull and Push Credentials

A build pipeline typically pulls a base image and pushes the resulting image. While one credential can be used if the registry only supports a combined scope, separate them whenever possible:

- **Pull-only identity:** reads allowed base images or artifacts.
- **Push identity:** writes images to the target build repository.
- **Runtime pull identity:** reads images during deployment or workload startup.

Separating permissions limits the impact if a runtime credential leaks: an attacker cannot push forged images into the repository. Conversely, if a build token leaks, write access remains confined to the permitted repository.

Example permission matrix:

| Repository | Build job | Scan job | Production runtime |
|---|---|---|---|
| `base/java-runtime` | Pull | Not needed, or Pull if scanning base | Not needed directly |
| `team/orders` | Push and Pull if needed | Pull | Pull |
| `team/payments` | No access | No access | No access |

If a pipeline promotes images from a staging repository to a production repository, grant read on the source and write on the destination; never grant write access across all repositories.

### 10. Scope Permissions by Repository, Project, and Environment

Good credentials should be restricted along multiple dimensions when supported by the registry:

1. **Repository:** act only on the required image repository.
2. **Action:** separate pull, push, delete, and manage.
3. **Project/group:** authorize only specific CI projects.
4. **Environment:** use distinct identities for staging and production.
5. **Branch/tag:** allow only protected branches or release workflows to push release tags.
6. **Audience/subject:** accept OIDC tokens only from specific workloads.

For instance, an external pull request job can run unit tests and build an image locally without receiving push credentials. Only release jobs from protected branches or protected environments may obtain push tokens. This is especially important for pipelines running code contributed by external parties.

Do not rely solely on checking branch names inside scripts to guard secrets. Use protected variables/environments, approval gates, or registry/identity-provider trust policies so pipeline edits cannot bypass the restriction.

### 11. Keep Credentials Out of Images and Build Layers

Registry credentials are for logging into the registry in the pipeline, not application data meant to live inside the image. Do not pass tokens through Dockerfile `ARG` or `ENV`:

~~~dockerfile
# Do not use for credentials
ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=$REGISTRY_TOKEN
~~~

`ARG` can appear in metadata/build history or cache depending on the builder; `ENV` is stored in the image configuration and persists when inspecting or running the container. If a build needs access to private packages or private sources, use a BuildKit secret mount:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=package_token \
    TOKEN="$(cat /run/secrets/package_token)" && \
    /usr/local/bin/fetch-private-dependency --token "$TOKEN"
~~~

Pass the secret during the build:

~~~bash
docker buildx build \
  --secret id=package_token,env=PACKAGE_TOKEN \
  -t registry.example.com/team/app:build .
~~~

A secret mount is active only during that `RUN` instruction and is not automatically committed into the layer like a regular file. Even so, scripts inside `RUN` can still leak the token if they echo it, write it to an artifact, embed it in URLs/logs, or save it elsewhere on the filesystem. Build secrets reduce accidental storage in images; they do not make untrusted build code safe.

Credentials used to push images should be supplied at the login/push step after the build completes, and do not belong in the Docker build context.

### 12. Pipelines with Pull Requests from Forks or Untrusted Code

A common risk is a job receiving secrets and then running scripts controlled by a contributor. If a pull request from a fork can modify workflows, Dockerfiles, or build scripts, push tokens could be exfiltrated.

Principles:

- Do not grant push credentials to pipelines running code from forks or untrusted sources.
- Separate pull request validation workflows from release workflows.
- Fetch credentials only in jobs that perform registry operations, as late as possible.
- Use protected branches, protected environments, and approval gates.
- With OIDC, bind subject/audience/branch/environment in the trust policy.
- Restrict runner privileges and network egress for untrusted jobs.
- Never reuse workspaces or Docker configs from trusted jobs for untrusted jobs.

Simply marking a secret as masked/protected in CI may be insufficient if a workflow can trigger on unintended branches or events. Verify your CI platform's exact semantics.

### 13. General Pipeline Example Using Secrets and Docker Login

A build/push job can execute in this order:

~~~yaml
steps:
  - name: Build image
    run: docker build -t registry.example.com/team/orders:$IMAGE_TAG .

  - name: Login to registry
    env:
      REGISTRY_USER: CI_SECRET_REGISTRY_USER
      REGISTRY_TOKEN: CI_SECRET_REGISTRY_PUSH_TOKEN
    run: |
      printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
        --username "$REGISTRY_USER" \
        --password-stdin

  - name: Push image
    run: docker push registry.example.com/team/orders:$IMAGE_TAG
~~~

This YAML example illustrates the flow, not a complete workflow for a specific CI provider. `CI_SECRET_REGISTRY_USER` and `CI_SECRET_REGISTRY_PUSH_TOKEN` are placeholders for platform secret bindings. Expression syntax, secret declarations, OIDC permissions, and shells depend on the platform. In real pipelines, place login before pulling private base images if needed, or before pushing once the build finishes.

Use unique tags tied to commit/build and record the digest returned by the registry. Do not use mutable tags like `latest` as the sole release identifier. Credentials only govern repository write access; tag immutability policies and signing/attestation serve as additional layers of control.

### 14. Example Obtaining Credentials via OIDC Before Pushing

Hypothetical command flow for an OIDC-enabled system:

~~~bash
# The CI platform supplies the identity token via a runner-specific mechanism.
# The exchange command below is a placeholder; replace with registry API/CLI.
OIDC_TOKEN="$(ci-oidc-token --audience registry.example.com)"
REGISTRY_TOKEN="$(registry-exchange-token \
  --identity-token "$OIDC_TOKEN" \
  --repository team/orders \
  --scope push,pull)"

printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username ci-build-orders \
  --password-stdin

docker push registry.example.com/team/orders:"$IMAGE_TAG"
~~~

`ci-oidc-token` and `registry-exchange-token` are illustrative names, not standard universal CLIs. Replace them with integrations supported by your CI/registry provider. Never save `OIDC_TOKEN` or `REGISTRY_TOKEN` into artifacts, and avoid enabling shell tracing in this section.

If the exchanged token receives `push,pull` permissions for the entire registry, check whether the scope is genuinely restricted to `team/orders`. Scope names in the example are illustrative; each registry has its own syntax and permission mappings.

### 15. Lifetimes, Refreshing, and Long-Running Jobs

Short-lived tokens shrink the window of exposure if leaked, but pipelines must handle mid-job expiration:

- Estimate build, scan, and push durations based on the largest image.
- Mint tokens close to when they are needed rather than acquiring them early and idling.
- Check expiry before long operations if the API provides it.
- If the registry supports refresh or token exchange, fetch a new token before the current one expires.
- If refreshing is impossible, divide jobs into clearly bounded stages and re-authenticate as needed.
- When a token expires, do not retry infinitely with the same credential; stop and acquire a fresh credential or fail clearly.

TTL must balance security and reliability. A token shorter than the longest upload time causes repeated job failures; an overly long token extends the window an attacker can exploit if stolen. Measure actual pipeline durations and select a TTL within provider limits.

### 16. Credential Rotation and Revocation

Static credentials require lifecycle management:

1. Create a new credential with the same minimal scope.
2. Update the CI/runtime secret store.
3. Test pull/push on a test repository or safe job.
4. Switch workloads to the new credential.
5. Confirm no remaining jobs or runtimes depend on the old credential.
6. Revoke the old credential.
7. Record the rotation timestamp, owner, and verification results.

Do not revoke an old token before verifying the new credential works if doing so would disrupt releases or runtime pulls. For credentials suspected of exposure, prioritize immediate revocation per incident procedure, then re-issue and audit affected images/tags.

Periodic rotation does not replace event-driven revocation. Revoke immediately when personnel or runners lose authorization, repository ownership changes, a pipeline is deleted, a secret appears in logs, or anomalous token usage occurs.

### 17. Auditing and Monitoring Credential Usage

Registry audit logs should make it possible to identify:

- The authenticated principal or robot account.
- The accessed repository/tag/digest.
- The action performed: pull, push, delete, or permission change.
- Timestamp, source IP, or runner identity where available.
- Success/failure status.
- Non-sensitive token/credential ID or key ID to support revocation.

Never record raw tokens in audit logs. If a registry only logs one generic username across many pipelines, tracing the source of an action becomes difficult; separate principals by project/workload wherever possible.

Watch for anomalies such as pushes from unfamiliar runners, pushes to production repositories from unauthorized branches, pulls from unexpected regions, or activity outside release windows. Audit logs must be retained per security policy with restricted access.

### 18. Pull Credentials for Runtimes and Clusters

CI push credentials should not be installed on production hosts just so runtimes can pull images. Runtimes typically only need pull access:

- Use repository-scoped read-only deploy tokens or robot accounts.
- With Kubernetes, store credentials in an `imagePullSecret` or use the platform's credential provider/identity integration.
- Restrict secrets by namespace/service account when supported.
- Avoid sharing one all-access pull secret across every workload if separation is feasible.
- Prefer credential providers that automatically refresh tokens when supported by the registry/cloud.
- Ensure secrets are encrypted at rest in the control plane/secret store with restricted read access.

An image pull secret in Kubernetes does not automatically make a token secure if every user can read Secrets in that namespace. RBAC, encryption at rest, node access, and service account permissions all form part of the protection boundary.

### 19. Keeping Credentials Out of Logs and Caches

Operations to control:

- Never enable `set -x` or debug tracing while secrets are present.
- Never `echo` a token to verify the secret store.
- Never embed tokens in URLs, as URLs frequently appear in proxy logs and error reports.
- Never write Docker config, credential files, or shell environments into artifacts.
- Never cache directories containing Docker config across jobs of differing trust levels.
- Never store core dumps or debug bundles that may contain tokens without controls.
- Use CI masking as a secondary safeguard and inspect logs after trial runs.
- Delete temporary files and log out when the job finishes; use ephemeral runners to limit residual data.

When debugging authentication issues, log the registry hostname, non-sensitive username/service identity, intended scope, HTTP status, or redacted error codes. Never log `Authorization` headers, token responses, or request bodies containing credentials.

### 20. Reference Permission Model

~~~text
                 +-------------------------+
                 | CI build identity       |
                 | pull base, push build   |
                 +------------+------------+
                              |
                              v
                    Registry: staging repo
                              |
                    scan / sign / approve
                              |
                              v
                 +-------------------------+
                 | Release/promote identity|
                 | read source, write dest |
                 +------------+------------+
                              |
                              v
                    Registry: release repo
                              |
                    deploy by digest
                              |
                              v
                 +-------------------------+
                 | Runtime pull identity   |
                 | read-only on release    |
                 +-------------------------+
~~~

The CI build identity does not need permission to delete release images. The runtime pull identity does not need push access. The release identity can run as a separate job gated by approval and only operate after image scan and signature policies pass.

### 21. Checklist for Issuing Pipeline Registry Credentials

- [ ] Identify repositories and operations required by each job.
- [ ] Separate pull, push, delete, and admin permissions.
- [ ] Use service identities/robot accounts instead of personal accounts when possible.
- [ ] Prefer OIDC federation or workload identity for short-lived tokens.
- [ ] Bind issuer, audience, subject, project, branch, and environment.
- [ ] If using static tokens, enforce minimal repository scope and expiration dates.
- [ ] Store tokens in a CI secret store or secret manager; never commit to repositories.
- [ ] Never pass tokens as command-line arguments; use stdin or provider mechanisms.
- [ ] Protect Docker config and use a credential helper or per-job `DOCKER_CONFIG`.
- [ ] Never place registry credentials in Dockerfile `ARG`/`ENV`, build context, or image layers.
- [ ] Never grant push secrets to jobs running untrusted/forked code.
- [ ] Set TTLs long enough for pull/push operations with refresh support for long jobs.
- [ ] Establish owners, rotation schedules, and emergency revocation procedures.
- [ ] Use separate principals for build, scan, release, and runtime where appropriate.
- [ ] Audit pull/push/delete operations by principal and repository.
- [ ] Never log raw tokens, `Authorization` headers, or Docker config.
- [ ] Pin images by digest and record artifacts published by the pipeline.

Registry credentials govern access to the artifacts your pipeline produces and distributes. Assigning the right identity, right repository, right actions, and right lifetime allows pipelines to pull and push reliably without granting unnecessary administrative power. Prefer OIDC/workload identity and short-lived tokens; when static tokens are required, store them in a secret store, pass them via stdin or credential providers, separate push permissions from runtime pull permissions, rotate/revoke under strict control, and audit by principal. Credentials should exist only within the scope of the job or workload that needs them—never as part of source code, images, build layers, or logs.
