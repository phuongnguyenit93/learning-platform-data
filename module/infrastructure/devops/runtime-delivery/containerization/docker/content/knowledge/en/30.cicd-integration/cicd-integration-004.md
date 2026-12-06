# Least-Privilege Registry Permissions and Build-Time Secrets

## 1. Problem: Which Permissions Does a Pipeline Need, and for How Long?

A Docker pipeline typically passes through: source checkout, pulling base images, testing, building the app, pulling private dependencies, pushing the image, and deploying. If the entire pipeline is given **one registry admin account with a long-lived password**, every step—even a job running code from an untrusted pull request—can become a credential-leak vector or modify/delete artifacts belonging to other applications. If the Dockerfile uses `ARG TOKEN` or `COPY .env` to download private packages, secrets can also end up in image layers, build metadata, logs, or shared caches.

The principle of **least privilege** is: **right identity → right resource → right action → right environment → right duration**. For Docker CI/CD, this has two distinct yet connected sides:

1. **Registry authorization:** Who may pull, push, tag, overwrite, delete, or administer images in which repository/namespace? A job that only reads must never hold a write token; production runtime must never hold a push token by default.
2. **Build-time secret access:** Which `RUN` step needs a private package credential or SSH agent? How long does the secret exist, over which channel is it passed, and is it persisted in the image, cache, or logs? Building a public image does not require seeing private deployment secrets.

Example for an organization with registry `registry.example.com/team/api`:

- Pull request jobs only pull approved base images and run tests; they cannot push to `team/api`.
- Build jobs on protected branches may push **only** to `team/api` (and optionally a dedicated cache repo), never delete arbitrary repos or manage the registry.
- Signing/promotion jobs require separated permissions per policy; not necessarily the same identity as the build job.
- Staging and production deployments only need to **pull** approved digests; runtime secrets are delivered per workload/environment and are **distinct** from Docker build secrets.
- Registry administrators (retention, deletion, users, policy) must use separate accounts and workflows.

A core takeaway: **A successful `docker login` does not prove a token has properly scoped permissions**, and **a successful `docker build` does not prove secrets were kept out of the image**. Both policies and verification evidence are required.

### 1.1. Learning Objectives

After this lesson, you can:

1. Distinguish authentication (verifying identity) from authorization (granting permissions on repositories and actions).
2. Design a scope matrix across job, branch/tag, environment, and image repository: `pull`, `push`, tag management, delete, robot account.
3. Explain short-lived tokens, workload identity/OIDC federation, trust boundaries, and why a pipeline-wide registry admin account is dangerous.
4. Use `docker login --password-stdin`, `DOCKER_CONFIG`, or credential stores properly without exposing passwords in CLI arguments/logs.
5. Separate **build-time secrets**, **runtime secrets**, **registry pull credentials**, **signing keys**, and **cache credentials**.
6. Use BuildKit `RUN --mount=type=secret`, `--secret`, and `RUN --mount=type=ssh` with appropriate target/UID/mode.
7. Explain why `ARG`, `ENV`, `COPY`, a subsequent `RUN rm`, or `.dockerignore` alone **is not** a secure secret management system.
8. Identify exposure risks from layers/history/provenance, external cache exports, debug logs, build outputs, remote builders, and the supply chain.
9. Complete a lab using a **dummy token** to prove a secret appears only inside one `RUN` step and is absent from the runtime image.
10. Design CI/CD gates: untrusted pull requests receive no publishing secrets; protected release builds push by digest; deployments are pull-only.
11. Build checklists for rotation, revocation, auditing, and incident response when tokens leak or images contain secrets.

This lesson belongs to the **CI/CD Integration** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Knowledge of Docker Engine, Dockerfiles, BuildKit/Buildx, images/registries, Compose/Swarm, and resource controls is applied to build pipelines that are **artifact-traceable, least-privileged, leak-free, and recoverable on failure**.

> **Practice Boundary:** All registry hostnames, tokens, repositories, and accounts below are **placeholders** unless marked as lab dummies. Never paste real credentials into chat, tickets, Dockerfiles, or shell history. Run labs only on authorized Docker Engines/CI; never alter real registry RBAC, rotate live tokens, or push images externally without owner approval. Commands in this document were not executed on a host at authoring time.

## 2. Threat Model: Where Can Secrets Leak?

### 2.1. Along the Pipeline Data Flow

```mermaid
flowchart TD
    SCM["Git / Pull Request\nsource trust boundary"] --> Runner["CI runner\nidentity & job permissions"]
    IdP["OIDC / Vault / Registry IAM\nshort-lived credentials"] --> Runner
    Runner --> Builder["Docker BuildKit / Buildx\nlocal or remote builder"]
    Builder --> Registry["Container registry\nimage & cache repositories"]
    Registry --> Deploy["Staging / Production\npull digest only"]
    Runtime["Runtime secrets\nDB / API credentials"] --> Deploy
    Runner --> Logs["CI logs & artifacts\nredaction / retention"]
    Builder --> Caches["Build cache / provenance\nattestations / SBOM"]
    Builder --> Image["Image config & layers\nmust not contain secrets"]
    Image --> Registry
```

Secrets can touch many surfaces:

| Exposure Point | Common Leak Vector | Control Direction |
| --- | --- | --- |
| Pull request source/scripts | Untrusted branch code prints or exfiltrates tokens externally | Never grant sensitive tokens to untrusted PRs; separate jobs/trust levels |
| CI environment | Token lives for entire job; visible to subprocesses or `env` dumps | Job-scoped variables, supplemental masking, short lifetimes |
| Docker CLI flags | `docker login -p ...` recorded in process args/history | `--password-stdin` or reviewed login actions |
| Docker client config | `~/.docker/config.json` stores auth material/credential-store refs | Isolated `DOCKER_CONFIG`, credential helpers, cleanup, ephemeral runners |
| Build context | `.env`, SSH keys, backup files accidentally sent | Minimal context, `.dockerignore`, keep secrets outside workspace |
| Dockerfile `ARG/ENV` | Metadata, image history/provenance, or logs record tokens | Never use ARG/ENV for secrets |
| Image layers | `COPY key` followed by `RUN rm key` leaves data in prior layer | Never COPY credentials into an image |
| `RUN` outputs/cache | Script prints token or writes it to committed outputs | Secret mounts, no echo/copy, inspect outputs |
| External build cache | Exporting layers/cache records to broadly readable registry/bucket | Cache repo ACLs, export policies, content review |
| Remote BuildKit | Off-runner builder gets secrets or private dep access | Trusted builder/operator, encrypted transport, access/audit |
| Image registry | Pushed to public/wrong namespace, tag overwritten | Scoped push, repo visibility/retention, immutable release tags |
| Deployment runtime | Production pod/service holds push token instead of pull-only | Separate deploy pull-only identity, separate runtime secrets |

**Principle:** A secret should exist only where it is **genuinely required for processing**, never across the entire pipeline. Scoping authorization does not replace bounding lifetime, and vice versa.

### 2.2. Who Are the Threat Actors to Defend Against?

Consider at least these categories:

- **Untrusted contributor/PR:** modifies Dockerfile, build scripts, dependencies, or CI config on an unapproved branch to read secrets/SSH agents.
- **Compromised dependency:** a package install script inside `RUN` can read secrets mounted in that step or indirectly via environment variables.
- **Compromised runner/builder:** an overly privileged agent whose logs/artifacts or caches are accessible to unauthorized parties.
- **Overprivileged automation token:** a token with push/delete/admin across many repos; one leak compromises the entire registry.
- **Misconfigured deployment:** a runtime workload carrying build credentials or registry push tokens unnecessarily.
- **Insider error:** accidentally pushing an image to a public namespace, logging an Authorization header, or sharing one token across environments.

No single Docker flag blocks all these paths; combine **registry permissions + pipeline trust gates + secret mounts + artifact controls + auditing**.

## 3. Authentication vs. Authorization: What Does a Registry Token Say?

### 3.1. Authentication: Identifying the Client

The Docker CLI can authenticate with credentials from:

- A human user account (usually avoided in long-lived automation).
- A service/robot account provisioned for a CI job.
- A registry token with restricted TTL/scope.
- Ephemeral credentials minted via workload identity/OIDC federation and registry/cloud STS.
- Registry/cloud-specific credential helpers generating CLI-compatible tokens.

`docker login` configures/stores registry authentication for the Docker client; it is not "logging in with cluster-wide root" across registries. Scope, expiry, and rights are enforced by the registry/IAM provider.

### 3.2. Authorization: Which Action Is Allowed on Which Object?

In OCI/Docker Registry token models, common concepts include:

- Repository name, e.g., `team/api`, `team/base`, or `team/build-cache`.
- Actions **pull** (download manifests/blobs) and **push** (upload blobs/manifests).
- Possibly delete, tag management, package administration, or namespace/team management depending on provider; **do not** assume uniform action names across vendors.
- Scoping by repository/project/namespace, not merely registry hostname.
- Expiration/TTL and audience/issuer constraints where supported.

**Conceptual syntax** of a token claim might look like:

```text
resource: repository:team/api
actions:  pull,push
expiry:   2026-12-01T00:00:00Z
audience: registry.example.com
```

This is an **illustrative model**, not a real token or copy-paste config for every registry. Products vary—RBAC may apply per project, service account, IAM role, or repository policy. Never assume `pull,push` permits `delete` or changing visibility; check the provider's actual policy.

### 3.3. Registry Hosting Credentials Are Not Image Signing Identity

A registry token answers "can this job push blobs/manifests to this namespace?". It **does not prove** the image is safe or built by a trusted builder. Supply-chain trust requires combining:

- Git revision/code review and protected branches.
- Build attestations/provenance from trusted CI.
- Test results, vulnerability scans, and SBOMs per policy.
- Immutable image digests for release promotion/verification.
- Artifact signing/verification via approved mechanisms when required.
- Registry namespace/retention/immutability policies and audit logs.

An actor authorized to push to a repository can still push a malicious image if that account is compromised. Thus **least privilege reduces blast radius**; it does not replace code signing, CI integrity, or approvals.

### 3.4. Tags Are Proof of Neither Permissions nor Content

An image tag such as `api:stable` is a name that can be moved to a different digest if the registry allows overwrites. When a build job pushes `registry.example.com/team/api:stable`:

- The job needs appropriate push rights and may be able to update the tag.
- Deployers should reference the approved digest per release policy.
- Push rights should not be granted to every branch merely because they share a tag naming convention.
- If the registry supports immutable tag policies, use them to protect versioned release tags.
- Rollbacks must retain the old digest and pull capability rather than relying on mutable tags.

### 3.5. Never Use Registry Admin Credentials as a Shortcut

An admin account typically carries broad powers: modifying project settings, adding users, deleting repos, changing policies, or viewing many namespaces. Using an admin token for `docker pull`/`docker push` across every CI job creates an enormous blast radius.

If a build job only needs to push `team/api`, grant an identity scoped to `pull/push` on that repository (and the cache repo if actually used); never grant registry-wide rights. A deploy job needs only to pull digests from `team/api`, avoiding push/delete. Where a registry requires pull rights during push to reuse layers/blobs, test against the real provider; the rule remains **the smallest permissions needed to complete the operation**, not shrinking permissions until builds break and then flipping on admin.

## 4. Least-Privilege Matrix by Source, Job, and Environment

### 4.1. Reference Matrix

| Actor/Job | Trigger Trust | Registry Permission | Build/Deploy Secrets | Notes |
| --- | --- | --- | --- | --- |
| PR from fork/untrusted branch | Unreviewed code | Pull public/base, or private pull only via reviewed safe mechanism | **None**: no push token, release signing key, or prod secrets | Can build/test secret-free; reduce runner privileges |
| CI tests on protected `main` | Merged commit past review | Pull base/dependency images | Minimal test credentials only if mandatory; no prod secrets | Token lives only for the job |
| Image build/publish | Protected branch/tag + approved workflow | Pull base + push **team/api** | Read-only private package token, job-scoped | No delete/admin on other repos |
| Build cache publish | Trusted build jobs | Pull/push dedicated **team/api-buildcache** | No production runtime secrets | Cache ACLs and poisoning protection |
| SBOM/scan | Approved image digest | Pull-only | Read-only scanner access, separate DB/config | No image push unless scanner publishes artifacts per policy |
| Signing/attestation | Protected release gate | Often no image push needed if separate artifact store; system-dependent | Signing identity/key granted only at signing step | Use keyless/workload identity when supported |
| Staging deployment | Approved digest | Pull-only on service repo | Staging secrets, no prod credentials | Staging boundaries isolated from production |
| Production deployment | Approved release + approval | Pull-only on service repo | Prod secrets delivered to runtime, not builder | Separate deploy identity and runtime identity |
| Registry administrator | Approved ops task | Admin/retention/role management as needed | Separate management credentials | Never used in routine build scripts |

This is a template for a single service; organizations may partition pipelines further by team, registry, trust domain, or release model. The core idea is **distinct responsibilities → distinct identities/permissions**, not necessarily distinct static account names per step if ephemeral workload identities cleanly separate scopes.

### 4.2. Never Grant Publishing Secrets to Untrusted PR Code

A PR can edit `Dockerfile`:

```dockerfile
FROM alpine:3.21
RUN echo "testing"
```

Yet a malicious contributor can also alter build scripts to read variables/secret mounts or exfiltrate data over the network. If an untrusted PR receives a registry push token, the PR author can:

- Push a different image into the release repository.
- Abuse the token against out-of-scope repositories if permissions are broad.
- Exfiltrate credentials via logs or network calls.
- Poison build cache artifacts if sharing a cache namespace with protected branches.

Therefore:

- Separate **secret-free PR test workflows** from **publish workflows running after protected branch/approval**.
- Default CI token permissions to minimal, elevating only in the specific job that needs it.
- Never allow PR code to modify a workflow or build an artifact later consumed directly by a privileged workflow without validation/approval.
- Treat triggers like `pull_request_target` with extreme caution when checking out and executing PR code under privileged credentials: it is a dangerous trust boundary if mishandled.
- Never treat log secret masking as a barrier against a script permitted to read the token.

### 4.3. Environment Boundaries Matter as Much as Repository Boundaries

A token authorized to pull/push in `staging` must not be able to alter production releases. Some organizations use separate registry repositories per environment:

```text
registry.example.com/team/api-ci
registry.example.com/team/api-staging
registry.example.com/team/api-prod
registry.example.com/team/api-buildcache
```

Others use the **same content-addressed image digest** and separate only deployment permissions per environment. Both can work if they ensure:

- Only approved workflows promote an artifact to production.
- Production does not arbitrarily rebuild from source at deploy time; it deploys the tested artifact.
- Registry permissions for publish, promotion, and deploy are separated and audited.
- Staging tokens grant neither prod admin/push nor prod runtime secrets.
- Tags/digests/retention policies protect rollback capability.

Copying images across separate registries is not mandatory purely for "separation"; understand your threat model, policy enforcement points, and artifact provenance.

### 4.4. Which Principal Actually Needs Which Secret?

| Secret/Credential | Purpose | Where to Provide | Where Never to Provide |
| --- | --- | --- | --- |
| Registry pull token | Pull private base/runtime images | Builder or deploy node needing pull | Untrusted PRs lacking safe isolation |
| Registry push token | Push images/cache to designated repo | Protected publishing job | Runtime containers, untrusted PRs, test jobs |
| Private package token | Download npm/Maven/PyPI packages | BuildKit `RUN` needing download, read-only | Final image, `ARG`/`ENV`, unrelated build steps |
| SSH agent/key | Clone private repo dependency when needed | BuildKit SSH mount in specific `RUN` | Dockerfile `COPY` and image layers, unrelated CI runners |
| Runtime DB password | App accesses DB after deploy | Secret manager/runtime secret mount | Docker build stage, registry login |
| Image signing key/identity | Sign image attestation/artifact | Trusted release signing step | Untrusted PRs, Dockerfile `RUN` |
| Cloud deploy identity | Deploy to target environment | Approved deployment job | Unit tests, `npm install`, Docker image |

**Authority in one system does not imply need in another.** A build job pulling a base image does not need the DB password; a runtime service needing the DB password has no reason to hold a registry push token.

## 5. Docker Registry Login: Passing Credentials to Docker CLI Without Spreading Them

### 5.1. `docker login` Should Exist Only in Jobs That Need Registry Access

Illustrative **insecure** usage:

```bash
# DO NOT USE: password/token appears in CLI arguments, history, and potentially logs.
docker login registry.example.com -u ci-bot -p super-secret-value
```

This line is purely an anti-pattern example, **not a valid password**. Systems can capture command arguments in logs and process listings; shell history, `set -x`, and CI debug logs can also leak it.

Prefer the CLI `--password-stdin` flag:

```bash
# REGISTRY_USER and REGISTRY_TOKEN must come from the CI secret store.
# Disable shell tracing before handling secrets.
set +x

printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

Explanation:

- The secret is passed via stdin rather than a `-p TOKEN` argument.
- `printf` avoids unexpected trailing newlines and does not print the token to the terminal when piped properly.
- **This does not protect against a compromised job**, dumped environment variables, or enabled shell tracing. Secret masking is defense in depth, insufficient if a script is allowed to read the secret.
- CI runners should be ephemeral, secrets injected only into required jobs, and tokens short-lived.
- Never hardcode credentials in scripts, workflow files, Dockerfiles, command examples, or Docker build contexts.

### 5.2. Where Does Docker Store Login State?

Docker CLI normally uses `~/.docker/config.json` (or the directory referenced by `DOCKER_CONFIG`) for client configuration. Registry credentials may be handled via:

- **Credential helpers/stores** such as OS keychains or registry-specific helpers when configured and supported.
- **Inline auth entries** in the config (often Base64-encoded), **not secret encryption**.
- Helper/token integrations with cloud IAM and provider authentication mechanisms.

`config.json` is not a public file; read access to it can allow using the auth material. Never upload `~/.docker` as a CI artifact, never `cat config.json` into logs, never mount the entire Docker config into an application container, and never commit it to a repository.

### 5.3. Isolate Docker Client Configuration per Job

On shared CI runners, a default login can write credentials into a home directory reused by subsequent jobs. Good practice uses **ephemeral runners** or a dedicated Docker config directory scoped to the publishing job:

```bash
# POSIX shell, run only in an authorized job/host.
umask 077
CI_DOCKER_CONFIG="$(mktemp -d)"
export DOCKER_CONFIG="$CI_DOCKER_CONFIG"

set +x
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin

# Only after necessary push/pull operations complete:
docker logout registry.example.com
unset REGISTRY_TOKEN

# A newly created config directory may contain only config.json;
# verify directory contents before cleaning it up per runner policy.
```

These commands can perform a real login if real variables are supplied; **never run in production without authorization**. Calling `docker logout` removes the entry from the Docker client config and **is not equivalent to revoking the token at the registry/IAM**. Clean up temporary Docker config directories securely per runner policy without sharing across PR jobs; if using a credential helper, review where the helper stores state and how it cleans up.

If a registry token is missing, **never substitute an admin account password** just because login failed. Inspect the CI identity's scope, TTL, and issuer.

### 5.4. Docker CLI Credentials and Docker Daemon Access Are Distinct Privileges

`docker login` supplies authentication for the client/builder to access a registry. It **does not grant** Docker daemon administrative rights in the sense of opening `/var/run/docker.sock`.

Conversely, an account able to access the Docker daemon socket (especially a rootful daemon) can spawn privileged containers, mount host paths, inspect runtime containers, control images, and perform sensitive operations. Having a pull-only registry token does not protect the host if a runner can call a full-privilege Docker daemon while executing untrusted PR code.

Therefore pipeline isolation must control **both Docker/BuildKit engine privileges** and registry token privileges:

- Avoid bind-mounting the host Docker socket into containers running untrusted PR code.
- Use runner/job isolation, ephemeral builders, and admission/policy controls where appropriate.
- Protect Docker contexts and API endpoints.
- Do not confuse rootless Docker with isolating a single user's entire workspace/registry; evaluate the exact threat model.
- For remote Docker daemons/Buildx builders, control who can connect and who operates the builder.

### 5.5. Expiry, Logout, Revocation, and Auditing Differ

| Action | Effect | Does Not Guarantee |
| --- | --- | --- |
| `docker logout` | Removes auth entry from Docker client config per CLI/helper behavior | Token invalidation at registry/IAM |
| Deleting temporary `DOCKER_CONFIG` | Reduces leftover credential state on runner (per cleanup policy) | Token absent from leaked logs/backups |
| Short token TTL | Limits abuse window | Token unusable while still valid |
| Revoke/rotate at IdP/registry | Disables or replaces token per provider semantics | Maliciously pushed images disappearing automatically |
| Audit login/push/delete | Traces actor, repo, and timestamp | Absolute prevention of misuse |
| Immutable tags + signing policy | Reduces risk of silent release overwrites | Protection against malicious artifacts from a trusted but compromised job |

Never treat "already logged out" as a sufficient conclusion during an incident. When a token leaks, **revoke it at the issuer, audit registry actions/artifacts, and remediate**.

## 6. BuildKit Secrets: Scoping to a Single `RUN` Step Instead of Baking into the Image

### 6.1. Why `ARG`/`ENV` Must Not Carry Secrets

A common Dockerfile mistake:

```dockerfile
# DO NOT USE TO PASS REAL TOKENS.
FROM alpine:3.21
ARG PRIVATE_TOKEN
ENV PRIVATE_TOKEN=$PRIVATE_TOKEN
RUN echo "Install private deps using token..."
```

Problems:

- `ARG` and `ENV` have build metadata semantics and **were not designed for secrets**; `ENV` also persists in the container runtime environment if kept in the final image.
- Values can appear in image config/history, CI build logs, provenance/attestations, or debugging outputs.
- `RUN` commands/scripts can accidentally print credentials or write them into caches or artifacts.
- A subsequent `RUN unset PRIVATE_TOKEN` layer does not erase data from prior metadata or layers.

Dockerfile `ARG` suits **non-sensitive parameters** like `BUILD_PROFILE` or `VERSION`. Build-time secrets should use BuildKit secret mounts or SSH mounts.

### 6.2. `RUN --mount=type=secret` Is Short-Lived

The Dockerfile frontend supports:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token \
    && printf 'artifact\n' > /artifact.txt
```

In this command:

1. BuildKit retrieves the secret with ID `build_token` from the build invocation/secret provider.
2. The secret appears at the default target `/run/secrets/build_token` **strictly inside that `RUN` step**, not as a `COPY` into an image layer.
3. `required=true` fails the build step if the secret is not provided per frontend semantics.
4. Once `RUN` finishes, the mount does not persist as a file in later stages or the final image **provided the Dockerfile does not copy the secret elsewhere**.
5. `/artifact.txt` is written from a public string; the secret is checked only for presence, never echoed to stdout or saved into the artifact.

**Warning:** A command inside `RUN` could deliberately `cp /run/secrets/build_token /artifact.txt` or send the token over the network. A secret mount **does not protect against the very code granted the secret**. Only mount secrets when the Dockerfile, build scripts, and dependencies are reviewed and inside an appropriate trust boundary.

### 6.3. Supplying a Secret from a File on the Client/CI Runner

Syntax example:

```bash
docker build \
  --progress=plain \
  --secret id=build_token,src=./lab-token.txt \
  -t local/secret-mount-demo:1 \
  .
```

`./lab-token.txt` is a dummy file that must be created **beforehand in the lab**, not a default file. `--secret` transfers secret data via BuildKit's secret channel rather than packaging it as a build context path. This is especially important when `.dockerignore` excludes the secret file from the context: **an ignored file can still be intentionally passed via a secret mount** if the CLI has read access to it.

Do not use `--secret` on an unsupported classic builder; verify Docker Engine/Buildx/Dockerfile frontend versions. CI can supply secrets via a secret provider or environment, though the CI environment's own scope and leak risks must still be managed.

### 6.4. Supplying a Secret from an Environment Variable

With a supporting Docker CLI/Buildx version:

```bash
# CI injects BUILD_TOKEN via secret manager; never echo token to logs.
# This example uses variable BUILD_TOKEN, not a real value.
docker buildx build \
  --secret id=build_token,env=BUILD_TOKEN \
  -t local/secret-mount-demo:env \
  --load \
  .
```

`env=BUILD_TOKEN` reads the value from the **client/build invocation environment**, without injecting `ENV BUILD_TOKEN` into the Dockerfile or final image. With `--load`, builder drivers/formats and platform support vary. In CI, some tools use dedicated secret providers to avoid holding values in environment variables longer than needed.

If using shorthand `--secret id=NAME`, default env/file resolution can vary by CLI version. To avoid ambiguity, **explicitly specify `src=...` or `env=...`** in verified workflows.

### 6.5. Configuring Secret Mount Target, UID/GID, and Mode

Some tools expect configuration at fixed paths, such as npm reading `.npmrc`. With a supporting BuildKit frontend:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY src/ ./src/
RUN npm run build
```

This is an **illustrative snippet** for a real repo with `package-lock.json`/`src` and a `build` script; it will not run without those files. The `npmrc` file supplied by CI must contain read-only credentials scoped to private packages, never an npm publish/admin token.

Important:

- If `npm ci` runs as a non-root user, `/root/.npmrc` is usually unreadable. Mount under the user's home, configure `uid`/`gid`/`mode` as supported by the frontend, or run the install step as an appropriately scoped build user before switching to a non-root final runtime user.
- **Never** `chmod 777` a secret mount or `COPY` it into the working directory.
- Package lifecycle scripts executed by `npm ci` **can read the secret mount** because they run in the same `RUN` step. Use only with trusted dependencies, lockfile/registry policies, and scoped permissions.
- Never record tokens in npm logs/caches or output artifacts; verify package manager behavior and redaction.
- A developer's `.npmrc` may contain tokens; prevent accidental copying into context/images via `COPY . .`.

Another pattern is mounting Maven settings solely during dependency fetch without copying `settings.xml` into the final runtime image.

### 6.6. Secrets Scoped per Step, Not Even per Dockerfile

Consider this Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN echo "Compile source without credentials"

RUN --mount=type=secret,id=private_repo_token,required=true \
    test -r /run/secrets/private_repo_token \
    && echo "Private credential is available for this step"

RUN echo "Package artifact after secret mount has ended"
```

Only the second `RUN` step sees the secret mount. However, code in that step can still access network/output paths allowed by policy, so restrict both the **scripts and dependencies executed** in steps receiving secrets.

Never grant a "read entire registry" token simply because one step downloads a single module. Where the package registry supports fine-grained tokens, grant read-only access to the exact package/project; keep image-push registry tokens separate from package tokens.

### 6.7. Secret Mounts and Reproducibility / Cache Keys

BuildKit typically **excludes secret contents from the cache key**. This is helpful because it avoids treating secret content as a public build input, but has consequences:

- Rotating a token while public inputs remain unchanged can still cache-hit the download step.
- If a private dependency behind a mutable URL/tag changed, output may stay stale even if a new token allows fetching the new version.
- Pin dependency versions/content digests/lockfiles and verify provenance.
- When cache invalidation is genuinely needed due to dependency-source changes, use a **managed non-secret** cache-bust value/version or rebuild the specific stage per policy; never put a token into `ARG CACHEBUST`.
- Never assume a step actually used a new token just because the build passed if that step hit cache; test credential validity in a controlled lab with `--no-cache`.

Keeping secrets out of cache keys **does not mean** cache outputs are automatically safe. If a script copies a token into an artifact, the cached layer can still hold the secret; review `RUN` outputs and behavior.

## 7. SSH, Private Git Contexts, and Three Distinct Auth Types

### 7.1. `RUN --mount=type=ssh` Provides an SSH Agent to One `RUN` Step

BuildKit example:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

# Simplified example: a real image needs openssh/git and verified known_hosts.
RUN --mount=type=ssh,required=true \
    echo "SSH agent would be available to trusted fetch command here"
```

With an authorized build command:

```bash
docker buildx build \
  --ssh default \
  -t local/ssh-build-example \
  .
```

`--ssh` forwards an SSH agent socket/identity into the **required `RUN` step**, unlike `COPY ~/.ssh/id_ed25519` into the image. Depending on Buildx/frontend, `--ssh default` uses the local SSH agent (`SSH_AUTH_SOCK`) or a configured provider.

**Do not use this minimal snippet for real cloning** because it lacks Git/OpenSSH, `known_hosts`/host-key verification, and a repository URL. In real workflows:

- Forward only an agent holding a read-only identity for the required repository.
- Verify remote host keys via managed `known_hosts`; never set `StrictHostKeyChecking=no` to silence warnings.
- Never forward an agent holding publish/admin privileges or host private keys to untrusted build steps.
- Never copy private keys into the image, build context, or `RUN` outputs.
- If the private repo offers read-only HTTPS tokens, consider an appropriate secret mount instead; SSH is not always necessary.

### 7.2. Private Git Build Context Differs from `git` Inside `RUN`

Two distinct situations:

1. **Builder fetches a Git repository as the build context:** Fetching occurs *before* Dockerfile `RUN`, so secret mounts inside `RUN` do not authenticate the Git context fetch.
2. **Dockerfile `RUN` invokes `git clone` for a private dependency:** Auth is needed inside that **RUN step**, via `--mount=type=ssh` or `--mount=type=secret`.

BuildKit supports secret IDs for Git HTTP authentication of **remote contexts** such as `GIT_AUTH_TOKEN`/`GIT_AUTH_HEADER` in supported workflows/versions. Configure them according to your version's docs and host policy; never embed tokens in remote Git URL query strings, which can leak via build logs, caches, or process metadata.

### 7.3. Registry Login vs. BuildKit Secrets vs. Runtime Secrets

| Mechanism | Stage Used | Who Consumes It | Persists in Final Image by Default? |
| --- | --- | --- | --- |
| `docker login`/registry credentials | Pull base, push image/cache, provider-specific context auth | Docker client/builder/registry auth | No by default, though misconfigured configs/mounts can leak |
| `RUN --mount=type=secret` | Single BuildKit `RUN` step | Private package downloads, temporary configs | No by default unless script copies the secret |
| `RUN --mount=type=ssh` | Single BuildKit `RUN` step | Git/SSH access via agent | No by default unless script writes keys/tokens |
| Swarm/Compose/runtime secrets | Container runtime | DB/API credentials, TLS material | Should never be baked into image |
| Signing identity/key | Release signing/attestation stage | Artifact provenance verification | Does not belong in app runtime |

**Never** substitute a production DB password for a Docker registry pull token, or give a credential with registry push rights to an HTTP-serving container.

### 7.4. Credentials Can Traverse Remote Builders

A Docker client can talk to a Buildx builder on a separate host. When supplying registry auth or BuildKit secrets, **the builder is its own trust boundary**:

- Who operates the builder, and who has root or permission to inspect processes/cache on it?
- Is network transport between client and builder properly authenticated and encrypted?
- Are build jobs/tenants isolated, avoiding shared builders for untrusted code alongside secrets?
- Are secrets/sessions scoped strictly to the single build invocation and lifetime?
- Can cache outputs be exported to a repository/bucket readable by other users?
- Do logs, attestations, or telemetry leak tokens or private URLs?

"Secret is absent from the final image" does not mean remote builder operators cannot observe it during the **`RUN` step executing it**. Use trusted builders, minimize privileges, and use short-lived credentials.

## 8. Post-Build Secret Leaks: Layers, Cache, Attestations, and Logs

### 8.1. Deleting a File in a Later Layer Does Not Erase Prior Layers

Example **prohibited with real secrets**:

```dockerfile
FROM alpine:3.21
COPY credentials.txt /root/credentials.txt
RUN rm /root/credentials.txt
```

Although a container's final filesystem may not show `/root/credentials.txt`, the bytes remain inside the `COPY` instruction's layer. Anyone able to pull or inspect image layers can recover them. The same happens when a secret enters build outputs and is deleted in another stage while earlier layers/caches persist.

You must **avoid creating a layer containing the secret in the first place**, rather than assuming later cleanup suffices.

### 8.2. Multi-Stage Builds Do Not Automatically Prevent Leaks

Multi-stage builds keep only the runtime artifact out of the final image rather than the full toolchain. However:

- A build stage exposed to a secret via `COPY/ARG/RUN` can still leave traces in build cache, exported cache, or logs.
- A broad `COPY --from=build /work .` in the final stage can accidentally copy a credential file into the runtime image.
- Different build cache export modes/drivers can include more intermediate records than expected; review sharing policies.
- A private dependency might carry sensitive data even if it is not a credential; artifact publishing policies must control it.
- Setting `USER nonroot` in the final image does nothing to remove a token baked into an earlier image layer.

Rule: **keep secrets out of layers in every stage**, mount only when required, verify artifact paths, and never export cache to a repo with overly broad read permissions.

### 8.3. Registry-Backed Build Cache Also Requires Dedicated RBAC

**Conceptual Buildx syntax** example:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/api-buildcache:main \
  --cache-to type=registry,ref=registry.example.com/team/api-buildcache:main,mode=max \
  -t registry.example.com/team/api:RELEASE_TAG \
  --push \
  .
```

Do not run verbatim because registry/name/tag are placeholders. Understand:

- `--cache-from` requires **pull** permission on the cache repository.
- `--cache-to` requires **push** permission on the cache repository plus builder/driver support.
- `--push` requires permission on the target image repository, which may differ from the cache repo.
- `mode=max` can export many intermediate build records; **do not default to it for private build artifacts or risky stages** without review.
- Untrusted PRs should only read trusted caches when policy permits; never let PRs overwrite caches consumed by protected releases.
- Release caches require appropriate retention/immutability or integrity controls to mitigate cache poisoning.

Even though a BuildKit secret mount is not saved in layers by default, **outputs from a command using a secret can still contain private data**; treat the cache repository as a governed artifact store.

### 8.4. Build Provenance, SBOMs, and Image History Must Not Hold Tokens

When using BuildKit/Buildx, image builds may produce provenance attestations, SBOMs, or build metadata. Ensure:

- Secrets are never passed via `ARG`/`ENV` so they cannot appear anywhere build info is recorded.
- Secret mounts/SSH agents are used, and only **non-sensitive** metadata is recorded.
- Repo/registry privacy and attestation retention are verified.
- Git commits, base image digests, dependency lockfiles, and release image digests are pinned.
- Tokens, credential-embedded private Git URLs, or secret mount contents are never printed in logs.
- Proving zero secret leakage requires inspecting image config/history/layers and artifact/supply-chain scanning within observation limits; **a single `grep` cannot prove total absence of secrets**.

### 8.5. Masking, Redaction, and Logging Policies

CI can mask registered secret values, yet masking fails when:

- A token is encoded, split, or transformed before being logged.
- A custom script sends a token over HTTP before CI masking applies.
- A debug step enables `set -x` and prints shell-expanded variables.
- Dockerfile `RUN cat /run/secrets/...` prints data to build logs.
- A package manager or external tool prints full URLs containing credentials.
- Uploaded artifacts or coverage reports include files from the workspace/build context.

Combine controls: minimal secret injection, trusted code, disabled tracing during sensitive steps, output redaction, restricted CI log access/retention, and DLP/security scanning per policy.

### 8.6. Verifying an Artifact Is a Chain of Evidence, Not a Single Check

A release review can verify:

1. Image digest/manifest and source revision from a protected job.
2. Dockerfile does not use `ARG/ENV/COPY` to embed credentials.
3. Secret mounts appear only on `RUN` steps requiring auth and are never copied to outputs.
4. Image config/history contain no obvious plaintext tokens or private values.
5. No unexpected files/layers exist in the final runtime image.
6. External cache exports and provenance leak no build secrets.
7. Logs and artifacts are redacted and access-controlled.
8. Registry repo, image visibility, signatures/attestations, and pull/push audits are intact.
9. Runtime tested under a pull-only/deploy identity needing no build credentials.
10. Token expiry, revocation, and secret rotation have recorded evidence.

Crucial technical truth: **BuildKit secret mounts are not a defense if the process receiving them is compromised**. Verification must cover source code, build steps, and dependency trust—not just Dockerfile syntax.

## 9. Safe Lab with a Dummy Build Secret: Does the Token Appear in the Image?

This lab requires no real registry login and no private dependencies. It verifies that a **secret mount can be passed to a `RUN` step without becoming a runtime file** if the build script does not intentionally save it. A negative test also shows `required=true` blocks builds missing the secret.

### 9.1. Prerequisites and Boundaries

- Docker Engine/BuildKit supporting Dockerfile `RUN --mount=type=secret`, with permission to build images in a lab environment.
- Image `alpine:3.21` already available or pullable from an authorized registry.
- Use a **new directory** to avoid overwriting existing files; pick another name if `ci-secret-lab` already exists.
- The lab secret is a **dummy string with no authentication value**; never use a production token, private key, or real password.
- Do not run on a shared runner or untrusted builder without authorization.
- No Docker socket mount in the build stage, no privileged containers, no external push, and no token rotation.
- For `docker buildx build` with drivers that do not auto-load images into the local store, add the appropriate output option; the lab uses plain `docker build` to minimize dependencies.

### 9.2. Create the Directory and a Restricted-Mode Dummy Token

POSIX shell on the lab host:

```bash
mkdir ci-secret-lab
cd ci-secret-lab

umask 077
printf 'DUMMY_TOKEN_FOR_LEARNING_ONLY_2026\n' > .lab-build-token
```

With `umask 077`, the new file normally grants read/write permission only to its owner. If `mkdir` fails because the directory exists, **do not proceed to overwrite files**; choose another name and work in the fresh directory.

This is only a **test file**, requiring no registration in any registry or cloud IAM. It will be supplied via BuildKit secret input, not included in the Docker build context.

### 9.3. Create `.dockerignore`

```dockerignore
.lab-build-token
.env
.env.*
*.pem
*.key
.git
```

Intent: the dummy file is excluded from the **ordinary build context**. When you explicitly pass `--secret id=lab_token,src=./.lab-build-token`, BuildKit uses its contents as a temporary secret mount. These are two separate channels: **build context** and **secret session input**.

### 9.4. Two-Stage Dockerfile with a Secret Mount

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
WORKDIR /work

RUN --mount=type=secret,id=lab_token,required=true \
    test -s /run/secrets/lab_token \
    && printf 'artifact created in trusted build step\n' > /work/result.txt

FROM alpine:3.21 AS runtime
COPY --from=build /work/result.txt /app/result.txt
USER 10001:10001
CMD ["cat", "/app/result.txt"]
```

Explanation:

- `RUN` will **fail if the secret is missing** because `required=true`.
- `test -s` only checks that the secret file exists and is non-empty. It **does not print the token** to logs and does not copy it into outputs.
- `/work/result.txt` contains only a public string. The final stage copies only that artifact, never `/run/secrets/*`.
- `USER 10001:10001` sets a non-root default for runtime; Alpine needs no username entry to run `cat` with a numeric UID.
- The lab adds no SSH credentials, private registry access, or network egress to the `RUN` step.
- The secret mount demonstrates the **secret-passing mechanism**; it does not certify other Dockerfiles as safe.

### 9.5. Build with the Dummy Secret Supplied

```bash
docker build \
  --progress=plain \
  --secret id=lab_token,src=./.lab-build-token \
  -t local/ci-secret-lab:1 \
  .

docker run --rm local/ci-secret-lab:1
```

Expected application output:

```text
artifact created in trusted build step
```

No line in the expected output should contain `DUMMY_TOKEN_FOR_LEARNING_ONLY_2026`. If the build fails due to Dockerfile frontend/BuildKit support, check `docker version`, Dockerfile syntax, and BuildKit settings; **do not switch to `ARG TOKEN` just to "make the test pass"**.

### 9.6. Negative Test: Omit the Secret

After the successful build, try building **without providing `--secret`**:

```bash
# --no-cache is used here solely to ensure the RUN step executes
# in this negative test, not as a general fix-all.
docker build \
  --no-cache \
  --progress=plain \
  -t local/ci-secret-lab:negative \
  .
```

Expect the build to **fail at the secret-requiring `RUN`** with an error indicating the required secret was not found, and tag `local/ci-secret-lab:negative` will not represent a successful image from this attempt. Exact output depends on BuildKit version. The expected failure is a **PASS for the negative security test**, not an error to bypass with privileged flags.

If the build unexpectedly succeeds, check whether you used the newly created Dockerfile, whether your BuildKit frontend supports `required=true`, or whether a CI/secret provider implicitly injected a source secret. Never mark PASS simply because a command returned 0 when rejection was expected.

### 9.7. Inspect Final Image and Runtime View

```bash
docker image inspect --format \
  'user={{.Config.User}} image_id={{.Id}}' \
  local/ci-secret-lab:1

docker image history --no-trunc local/ci-secret-lab:1

docker run --rm --entrypoint sh \
  local/ci-secret-lab:1 \
  -c 'test ! -e /run/secrets/lab_token && echo "PASS: build secret not mounted at runtime"'
```

Expected:

- Image has default UID `10001:10001`.
- `docker image history` does not print the dummy token **value**, though it may show the Dockerfile `RUN` instruction and secret **ID**.
- Runtime image has no `/run/secrets/lab_token` mount.
- Final artifact `/app/result.txt` contains the public line.

**Scope limit of check:** A single `test ! -e` and `docker history` do not prove with absolute certainty that every part of the image, cache, attestations, and logs is secret-free. In this lab, the Dockerfile was written not to copy the secret, illustrating the mechanism; real applications still require reviewing scripts/dependencies and controlling outputs/caches.

### 9.8. Clean Up the Lab Without Touching Anyone Else's Resources

Inside the **exact lab directory** you created, once the dummy file is no longer needed:

```bash
# Remove only the dummy file you created inside ci-secret-lab.
rm -f -- .lab-build-token
```

This does not revoke any real credential because the file is a dummy. The lab image may remain in local Docker images/build cache; if removing it, remove only the specific image after confirming no other workload uses it. **Never run `docker system prune -a --volumes` or delete broad Docker Root Dir contents** just to clean up a lab.

### 9.9. Lab Evaluation Criteria

| Check | Expected | If Different |
| --- | --- | --- |
| Build with `--secret` | Succeeds | Check BuildKit frontend, ID, source file, and permissions |
| Build missing secret/`--no-cache` | Fails due to `required=true` | Verify Dockerfile, cache/frontend, implicit injection |
| Runtime artifact | Contains only public string | Fix `RUN` so secret is never copied to output |
| `/run/secrets/lab_token` at runtime | Does not exist | Check external runtime mounts or modified image |
| `docker history` | Contains no dummy token value | Audit Dockerfile/logs/cache/metadata; don't just delete a later layer |
| `.dockerignore` | Excludes dummy file from context | Check context root and Dockerfile-specific ignore rules |
| Runtime privileges | Non-root UID | Check image `Config.User` and runtime overrides |

Technical conclusions from the lab must be based on **your own execution results in an authorized environment**. Output shown here reflects expected behavior from the sample Dockerfile; it was not executed at authoring time.

## 10. Designing a CI/CD Pipeline Along Trust Boundaries

### 10.1. Separating Build, Test, Publish, and Deploy Stages

```mermaid
flowchart LR
    PR["Untrusted PR"] --> PRTest["Build & test\nno publish secret"]
    Main["Protected main\nreviewed commit"] --> CI["Test / scan"]
    CI --> Build["BuildKit image\nscoped private deps"]
    Build --> Release["Push team/api\nscoped write token"]
    Release --> Record["Digest + SBOM\nprovenance / signature"]
    Record --> Approval["Staging / prod gate"]
    Approval --> Deploy["Deploy immutable digest\npull-only identity"]
    ProdSecret["Runtime secret manager"] --> Deploy
```

**A single workflow file does not mean every job shares one trust level.** Separate triggers, job permissions, environments, service accounts, artifact promotion, and approvals per stage.

### 10.2. PR Stage: Build and Test Without Publishing Credentials

A PR workflow should:

- Check out only the PR source commit in an isolated environment.
- Hold no production/staging registry push tokens, signing keys, or cloud deploy credentials.
- If tests need a private base image, use a reviewed broker/isolation pattern so PR code cannot read broad tokens, or use a prebuilt/sanitized base image from a trusted context.
- Never run untrusted PRs on a privileged self-hosted runner with a Docker socket and production secrets.
- Manage checkouts, scripts/toolchain dependencies, and GitHub/CI Actions versions.
- Never treat a "green PR build" as an artifact ready to deploy.

### 10.3. Publish Stage: Run Only from Protected Branches/Tags

The publish job must enforce:

- Trigger is a merged commit or release tag governed by branch protection/rulesets.
- Workflow definition is reviewed; never consume job scripts or workflows from untrusted artifacts without validation.
- CI identity has push permission strictly to the target image repository and cache repository, with short TTL.
- Private dependency tokens are read-only and used via BuildKit secret mounts.
- Build/test/scan explicitly identify commit, Dockerfile, platform, and dependencies.
- Tags include commit SHA/immutable version if used; **record the digest returned from build/push**.
- Never push debug files, private assets, or secret-containing intermediate images.
- Signing/attestation steps use a separately scoped identity per release policy.

### 10.4. Sample GitHub Actions Workflow for GHCR: Publishing from `main`

This example uses the **`GITHUB_TOKEN` automatically issued by GitHub Actions** instead of a long-lived registry admin PAT. It assumes the repository has a valid Dockerfile and appropriate package publishing permissions enabled. Action versions are illustrative; production should **pin reviewed commit SHAs**, audit sources, and update per policy.

```yaml
name: Build reviewed commit image

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v4

      - name: Normalize image repository
        shell: bash
        run: echo "IMAGE=ghcr.io/${GITHUB_REPOSITORY,,}" >> "$GITHUB_ENV"

      - uses: docker/setup-buildx-action@v3

      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ${{ env.IMAGE }}:${{ github.sha }}
```

Explanation:

- The job **triggers only on pushes to `main`**, never running publishing credentials directly on PR triggers. Crucially, `main` must be protected against unreviewed commits.
- Workflow defaults to `contents: read`; only the `publish` job receives `packages: write` in addition to source read access.
- `GITHUB_TOKEN` is scoped to the workflow/job lifecycle and GitHub permissions; it **is not automatically narrowed to a single image name in all organization configurations**. Check GHCR package/repository visibility and permissions; narrower org/namespace policies may still be needed.
- Lowercasing the image name in Bash is required because OCI registry names must normally be lowercase. This applies to GitHub-hosted Bash runners; other environments must normalize via their shell.
- The `github.sha` tag ties to the commit yet remains a **mutable tag if the registry allows overwrites**; record the actual digest returned by Buildx push in your release ledger.
- If the Dockerfile needs private packages, **add a separate BuildKit secret input** with a read-only credential rather than `ARG PRIVATE_TOKEN`. This example passes no build-time secrets.
- Production pipelines need pre-publish tests/scans, concurrency controls, and release approvals; this **sample focuses on registry permission scoping**, not a complete supply-chain policy.

**GitHub Actions Security Note:** `${{ ... }}` expressions in the Markdown example represent real GitHub Actions expression syntax. Secrets are not withheld from untrusted PRs merely by listing them in YAML; evaluate the exact event type and GitHub trust boundaries, especially `pull_request_target`.

### 10.5. When a Private Package Token Is Needed in a Protected Publish Job

Direct Buildx CLI approach in CI (with an injected env variable):

```bash
# Only inside a trusted publishing job; CI supplies PRIVATE_PKG_READ_TOKEN.
set +x
docker buildx build \
  --secret id=private_pkg_token,env=PRIVATE_PKG_READ_TOKEN \
  --tag registry.example.com/team/api:RELEASE_TAG \
  --push \
  .
```

Dockerfile usage:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=private_pkg_token,required=true \
    test -s /run/secrets/private_pkg_token
```

These snippets are **skeletons**; they do not perform a full package download or push, and image/reference/token values are placeholders. In real workflows, add the download step against a read-only-scoped repository, control artifact outputs, and verify tokens never enter layers, caches, or logs.

In GitHub Actions, you can pass secrets via `secrets`/`secret-envs`/`secret-files` on the Buildx action depending on version and source; verify secret IDs match Dockerfile mounts and pass inputs **only in trusted jobs**.

### 10.6. OIDC Federation: Reducing Long-Lived Tokens

Several registries and cloud providers let GitHub Actions/GitLab/other CI runners obtain **short-lived registry credentials** via OIDC workload identity. Conceptual flow:

1. The CI job runs on a trusted branch/environment.
2. CI mints an OIDC token describing job identity/claims.
3. The cloud IdP or credential broker verifies issuer, audience, and claims (repo, ref, environment, workflow).
4. The broker issues a short-lived access token scoped solely to pull/push on the selected repository.
5. CI uses the token to log in/push, after which the token expires or can be revoked.
6. Audits tie credentials to the run ID and source revision rather than a personal user account.

An OIDC token **is not a universal registry password**; configure trust in the cloud/registry and exchange it via a provider-supported step. Grant CI permission `id-token: write` **only to jobs that truly use OIDC**, never globally by default.

### 10.7. Release Ledger and Artifact Digest

After publishing, record:

```text
source_commit: <COMMIT_SHA>
image_repository: registry.example.com/team/api
release_tag: <IMMUTABLE_VERSION_OR_SHA>
registry_digest: sha256:<ACTUAL_MANIFEST_OR_INDEX_DIGEST>
target_platforms: linux/amd64,linux/arm64
build_pipeline_run: <CI_RUN_ID>
tests: <PASSED_RESULT_REFERENCE>
sbom/provenance: <APPROVED_REFERENCE>
approver: <RELEASE_OWNER_OR_POLICY>
```

Values above are placeholders. The registry **manifest/index digest** is the distributed content-addressed identifier; `docker image inspect .Id` is typically the **local image config digest** and must not be equated with the registry manifest digest. For multi-platform images, record the appropriate index/manifest digests to pin artifacts across platforms.

Never publish to production just because a `latest` tag exists; promotion should rely on the **digest/attestation of a tested build**.

## 11. Deployment: Pull-Only Registry Access and Runtime Secrets Separate from Build Secrets

### 11.1. Which Permissions Does a Deploy Job Need?

Deploying an already-built image may require only:

- Read access to approved release metadata/digests.
- Control over the **deployment environment** (Swarm manager, Docker host, or orchestrator API) per authorized RBAC.
- A **pull-only** registry credential or node-level image pull identity.
- Runtime secret manager access for the **exact deployed workload**, never build-time package tokens.
- Read-only observability/health/smoke-test permissions after rollout.

**Separation:** Deploy API permissions can be very powerful over the target environment. Even with a pull-only registry token, a job with full production Docker daemon access still requires review, approval, and auditing. Least privilege applies to the **deploy controller as well**, not just the registry.

### 11.2. Compose Deploys Released Images Rather Than Rebuilding Arbitrarily

Runtime Compose template:

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
    pull_policy: always
    restart: unless-stopped
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp
```

This is an illustrative example, **do not run verbatim**: the placeholder digest is invalid, and the application may need specific networks, secrets, users, writable volumes, ports, or healthchecks. Key points:

- Source code and BuildKit tokens **do not belong in runtime Compose specs**.
- Deploy by tested image digest instead of a mutable tag.
- The host/node holds pull-only registry permissions per policy.
- Runtime permissions (non-root, mounts, security context) are verified independently.
- Changing the image digest triggers rollout/recreation; `docker compose restart` does not automatically update image bytes.
- Compose `build:` should be absent from deployment specs when architecture mandates deploying only pre-released artifacts; never let production rebuild from source on the fly.

### 11.3. Swarm Services and Passing Registry Auth

In Swarm, the manager defines the service while worker nodes may need to pull the image onto each Docker Engine. Some workflows use:

```bash
# Illustrative only; requires manager privileges and proper registry auth.
docker service create \
  --name api \
  --with-registry-auth \
  registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
```

`--with-registry-auth` transfers registry authentication material from the client into Swarm so nodes can pull the image per Swarm mechanics; this is a **channel sending credentials into cluster state/control plane**, not a harmless flag. With a push or admin credential, exposure widens; if used, supply a **pull-only scoped credential** with appropriate TTL/rotation and secured manager state. Never print tokens or stack env to logs.

An alternative, depending on infrastructure, is provisioning image-pull identity directly on each node via supported registry/credential helpers or platform policy. Understand how credentials are retained/rotated and Engine versions.

### 11.4. Runtime Secrets Are Not GitHub/CI Build Secrets

For an application needing a runtime database password file:

- Create/rotate the secret in a runtime secret manager or Swarm secrets per procedure.
- Mount the secret only into the service that needs it.
- The app process reads the file at runtime without logging secrets to stdout.
- The build pipeline **neither needs nor receives** the production DB password.
- Have a rotation/restart rollout plan when the secret changes.
- Never deliver runtime secrets via `ARG` or `COPY`.

Conceptual Compose declaration:

```yaml
services:
  api:
    image: registry.example.com/team/api:RELEASE_TAG
    secrets:
      - db_password

secrets:
  db_password:
    external: true
```

Exact external secret delivery **depends on the Compose implementation/orchestrator**. This is a model declaration and does not create or secure the secret if the provider is unconfigured. Never copy plaintext production secret files into source just to "give Compose a secret".

### 11.5. Production Needs No Knowledge of the CI Push Token

A clean pipeline ends with:

```text
Build step:
  read private deps with read-only build secret
  push artifact using scoped image-push credential
  record digest and provenance

Deploy step:
  verify approved digest
  pull artifact with pull-only identity
  load only runtime secrets
  rollout and smoke test
```

If a production container must carry a push token to start, that signals a design flaw unless the app is explicitly an authorized **registry publisher** with its own policy. Ordinary HTTP services need no image-publishing permissions.

## 12. Diagnostic Runbook: Logged In Yet Pull/Push/Build Still Fails

An `unauthorized` or `permission denied` error does not by itself clarify whether credentials are wrong, repository scope is wrong, or a secret mount failed. First **identify which operation failed**: registry authentication, repository authorization, build-time download, image push, cache export, or deploy-time pull.

### 12.1. Common Failure Matrix

| Symptom | Possible Cause | Evidence and Correct Remediation |
| --- | --- | --- |
| `docker login` fails | Expired token, wrong username, registry host/CA/proxy/network mismatch | Confirm issuer, audience, TTL, hostname/CA; never print token; request scoped token |
| `docker login` succeeds yet `pull` denied | Authenticated identity lacks `pull` on target repository/tag | Check repository path, pull rights, and registry audit; do not grant admin |
| `pull` works yet `push` says `denied: requested access to the resource is denied` | Pull-only token or namespace/tag policy | Review push permission on exact repo, protected tags, quotas, and audit |
| `insufficient_scope` | Registry token lacks required action/repo scope | Inspect requested repo/action and IAM policy; add minimal missing scope |
| `403 Forbidden` after authentication | Missing repository/tag rights, org policy block, or provider-specific denial | Check provider-specific registry audit and scope; do not guess solely from HTTP code or escalate to admin |
| `401 Unauthorized` requesting `/v2/` | May be normal auth challenge or missing auth after challenge | Inspect full auth flow; do not conclude from a single 401 status |
| CI pushes `team/api` while scoped to `team/web` | Wrong repository name/tag | Compare fully qualified image ref against scope; do not open org-wide namespace |
| Image push succeeds yet cache export denied | Cache repo has separate auth | Check `--cache-to ref` and push rights on `team/api-buildcache` |
| `--cache-from` fails | Cache repo pull blocked, missing manifest, or unsupported driver | Verify cache pull rights, cache tag/ref, and Buildx driver |
| BuildKit reports `missing required secret` | `--secret` omitted, wrong secret ID, or missing source file | Match `id=...` across Dockerfile and CLI; verify dummy file existence/permissions |
| `RUN` gets `permission denied` reading secret mount | `RUN` user lacks read rights on target; wrong UID/GID/mode | Check `USER` and `target/uid/gid/mode`; never chmod secret world-readable |
| `RUN npm ci` returns 401 despite secret mount | Wrong token scope/TTL, npm registry mapping, config path/home mismatch | Verify tool reads config for active user/path and token is read-only for package |
| Private Git fetch fails before Dockerfile `RUN` | Credentials belong to remote Git **context fetch**, not `RUN` mount | Configure Git context auth/SSH per BuildKit source provider |
| `RUN git clone` reports host key verification failed | Untrusted or mismatched host key | Supply verified `known_hosts`; never disable `StrictHostKeyChecking` |
| PR job has no secret | CI intentionally withholds tokens from untrusted events | Design secret-free PR tests or use a trusted broker; never switch to a privileged trigger |
| Host shell logged in yet remote builder denied | Different Docker context/Buildx driver, credential forwarding, transport, or registry CA | Check selected builder, session auth, network policy, and builder permissions |
| Registry push expires mid-build | Credential TTL shorter than publish window; no refresh path | Mint/refresh via provider per policy before push; split build and publish instead of endless TTL |
| `docker history` shows token | Secret leaked via command/`ARG`/`ENV`/layer metadata | Halt publish, revoke, audit history/layers/cache/logs; rebuild cleanly |
| Token absent from history yet image suspected of holding secret | Secret may be in file/layer/output/attestation | Audit layers/artifacts/cache/provenance; never treat `history` grep as full proof |
| Deploy fails when Swarm workers pull image | Pull-only identity absent on nodes, wrong digest/tag, registry/network error | Check worker auth, image manifest/platform, and Swarm auth transport if used |
| Release pipeline hit by cache poisoning | Untrusted branch allowed to write same cache ref as protected build | Split cache repos/refs/permissions, verify rebuilds/provenance, invalidate suspect cache |
| Build passes yet runtime fails missing DB secret | Runtime secret manager/config not supplied | Fix deploy secrets; **never** bake DB tokens into Dockerfile |
| Job uses isolated `DOCKER_CONFIG` yet still leaks | Script logs config, uploads home dir, shared credential helper, or persistent runner state | Audit artifact collection, helpers, cleanup, runner isolation, and log access |
| Token revoked yet node still pulls image | Node has local image/cache or provider session refresh window | Inspect runtime pull path and registry audit; never treat cached pulls as token validity |

### 12.2. Six-Step Sequence to Avoid Over-Privilege

**Step 1 — Identify identity and trust level.** Is this a PR, protected `main`, release, or deploy job? Who operates the runner? Which Docker context/Buildx builder is selected? Are PR-supplied scripts running? **Never** start by asking for an admin token.

**Step 2 — Identify exact operation and resource.** For example, "push manifest to `registry.example.com/team/api:COMMIT_SHA`" differs from "pull base image `team/base@sha256:...`", and differs from "push BuildKit cache `team/api-buildcache:main`". Record exact hostname/repository/action, **never record the token**.

**Step 3 — Verify token issuance.** Did the secret store/credential broker inject the token into the intended trusted job? Is the token unexpired with matching issuer/audience/repository scope? Record run ID/policy ID; never log raw tokens or paste decoded real JWT payloads into tickets.

**Step 4 — Verify token transport.** For registry: Docker login helper/config and credential session. For BuildKit `RUN`: secret ID, target, `RUN` user, and source mode. For remote Git context: context fetch credentials. For runtime: node pull identity or Swarm auth transport. **Do not** patch the wrong layer.

**Step 5 — Retry with minimal scope.** After fixing scope/config, test the **permitted** operation (e.g., pushing to an approved test repo) and confirm **unauthorized** operations remain blocked by policy. Never attempt to push/delete in a production repo just to prove a token is overprivileged.

**Step 6 — Record evidence and prevent recurrence.** Store release/job IDs, action, repository, TTL/policy, builder identity, image digest, error reason, remediation, and redacted audit logs. Halt release if any sign of credential exposure appears.

### 12.3. Never Debug by Dumping the Entire Environment

Commands/actions to avoid in jobs holding real secrets:

```bash
# NEVER run in jobs containing real credentials:
env
printenv
set -x
cat "$HOME/.docker/config.json"
cat /run/secrets/private_pkg_token
```

In particular, the last line is purely a **prohibited example**; no such file exists in this lesson. Verify secret path existence and permissions with checks **that do not print contents to logs**, then test authorization via an allowed action on a test resource.

A relatively safe way to record environment evidence (still requiring authorization to view Docker config and filter output):

```bash
docker context show
docker version
docker buildx ls

# Check build frontend help instead of printing tokens:
docker build --help
docker buildx build --help
```

Even Docker/CI metadata can reveal sensitive org/repo names; share only within authorized channels. Never post full `docker info`, registry policies, or build logs publicly if they contain private endpoints.

### 12.4. Verify a Token Has Enough Rights Without Demanding Excess Rights

For publishing a service image: a token with `pull,push` on `team/api` needs no `delete`. If a registry provider requires specific rights such as repository creation, package write, or token exchange, adjust **based on actual provider behavior**. Never use an admin role as the baseline.

Build policy tests against a mock registry or test repo:

- Positive: pull from the target repo and push a new lab CI test tag.
- Negative: token cannot push to a different repo.
- Negative: pull-only deploy identity cannot push.
- Negative: PR job lacks publishing secrets.
- Negative: BuildKit `RUN` with `required=true` fails when the secret is missing.
- Positive: App runtime receives its needed runtime secret but holds no registry publishing credential.

Execute negative tests **only in an authorized test environment**—never probe authorization on another team's repository.

## 13. Rotation, Revocation, Incident Response, and Sustaining Least Privilege

### 13.1. Sound Credential Lifecycle

```mermaid
flowchart LR
    Request["Job starts\nidentity authenticated"] --> Grant["Broker/registry mints token\nrepo/action scope + TTL"]
    Grant --> Use["One trusted job/step\npull/push or build secret"]
    Use --> Verify["Record digest / audit\nnever log token"]
    Verify --> Expire["Token expires/revoked\nrunner cleaned up"]
    Expire --> Review["Reconcile policy\nvs. actual usage"]
```

Where long-lived credentials are unavoidable (due to provider limits), use a dedicated service account with a rotation schedule, secret store, owner, revocation plan, and alerts for unused dormancy. Avoid personal PATs spanning many projects with no expiration.

### 13.2. Short-Lived Tokens When Pipelines Run Long

If a Docker build takes 40 minutes while a token lasts 15 minutes, distinguish **when each token is needed**:

- Build-time private dependency access needs credentials only while fetching packages.
- Registry push tokens need validity only during push/cache export.
- Remote builders/registry sessions may require independent refresh.
- Mint tokens **just before use** or use an approved refreshing credential helper.
- Separate build/test from publish so a push token is not held throughout test execution.
- Never extend TTLs to months merely because jobs are slow; optimize the pipeline/broker flow.

The 15-minute/40-minute figures are illustrative, not universal across IdPs/registries.

### 13.3. When Suspecting Token Exposure, Prioritize Containment

Severity-ordered response:

1. **Stop further use:** revoke/disable compromised tokens or credentials at the issuer/registry; if a job is running, stop or isolate it per incident policy.
2. **Assess blast radius:** check whether the token was pull-only or push/delete/admin, which repos/scopes it covered, and its remaining validity.
3. **Preserve controlled evidence:** CI run IDs, redacted logs, registry access/push/delete audits, image manifests/digests, builder/cache artifacts.
4. **Verify artifact integrity:** were new images pushed, tags overwritten, caches poisoned, or unexpected signatures/attestations added?
5. **Recover:** rotate credentials in the secret manager, rebuild artifacts from trusted source/runners/builders, pin digests, and redeploy if needed.
6. **Remediate root cause:** fix pipeline trust separation, secret mount/ARG/ENV/COPY leaks, log retention, repo RBAC, and network isolation.
7. **Verify:** confirm old tokens are rejected by policy; confirm new jobs use properly scoped new tokens; re-test releases.
8. **Report:** timeline, impact, owners, audit trail, approvals, and control improvements.

If a credential entered a public image layer, deleting the tag does not erase copies already pulled/cached elsewhere. Treat the token as compromised, **revoke immediately**, and investigate where the artifact spread.

### 13.4. Suspected Untrusted Build Cache

If an untrusted PR was allowed to push cache under the same key/ref as a release workflow, that cache is no longer a trusted input. Actions:

- Isolate cache namespaces/refs by trust tier; releases import only from approved sources.
- Restrict push permissions to protected publishing identities.
- When cache compromise is detected, invalidate/rebuild cleanly from trusted inputs and verify artifacts/signatures.
- Audit provenance/attestations and source revisions rather than simply renaming a `cache:main` tag and trusting it again.
- Protect cache repositories against unauthorized deletion/overwriting per provider policy.

Reproducible, trustworthy builds require protecting not only dependencies, but also builders, caches, source checkouts, toolchains, and registry identities.

### 13.5. Auditing for Excessive Privileges

Questions to ask periodically:

| Check | Risk Signal | Remediation |
| --- | --- | --- |
| Token used by PRs | Untrusted PR holds push secret | Remove credentials from job/event and isolate runner |
| Token used by tests | Tests only pull yet token has write/admin | Narrow repository scope or swap identity |
| Registry repository | CI job can push to other namespaces | Scope permissions to exact package/repository |
| TTL | Token valid for months without cause | Short-lived/OIDC/rotation |
| User identity | Job uses former engineer's personal PAT | Workload/service identity with clear owner |
| Cache push | PR can overwrite trusted cache | Trust-split cache refs/RBAC |
| Docker config | Config/auth entry left on shared runner between jobs | Ephemeral config/runner + credential helper |
| Build output | Secret found in layers/history/provenance | Revoke, rebuild from trusted context, scan |
| Deployment | Runtime app holds registry push token | Replace with pull-only node identity |
| Registry operations | Off-schedule or out-of-scope push/delete | Audit/alerts, protected tags, approvals |
| Rollback | Only mutable tags exist, no digests | Release ledger/digest pinning and retention |
| Signing | Build/test job holds release key unnecessarily | Separate signing job/identity and approvals |

### 13.6. Runtime and Secret Assurance Does Not End with One Passing Job

A publish job may pass today, yet policy degrades if the organization:

- Relaxes branch protection to allow direct pushes to `main`.
- Feeds untrusted workflow artifacts into a job with `packages: write`.
- Moves runners to a shared self-hosted machine with an unisolated Docker socket.
- Opens a cache repository publicly or allows PR pushes.
- Copies a private package token into `ENV` as a build workaround.
- Switches production deploys from digests to mutable tags.
- Grants app runtime registry push rights to work around deploy pull failures.
- Stops registry auditing or credential rotation.

Enforce IAM/pipeline change management, periodic reviews, and re-verification whenever CI tools, Docker/BuildKit/Buildx versions, registry providers, or trust boundaries change.

## 14. Practice Scenarios: Choosing Scoped Permissions Instead of Admin

### 14.1. Scenario A — A PR Wants to Run `docker build` from a Contributor Branch

A contributor opens a PR editing `Dockerfile` and `package.json`. The PR job plans to use `registry-admin` to pull a private base image and run `npm ci` on a hosted runner.

**Task:** Classify source trust level and npm lifecycle-script risks. Propose a test design without publishing credentials, using a prebuilt/sanitized base or an approved credential broker for private pulls. Why does secret masking fail if the PR script can run `curl`?

**Key takeaway:** Never grant push/delete/admin or production secrets to unreviewed PRs; isolate both the CI job and Docker/BuildKit runner.

### 14.2. Scenario B — Build Needs to Download a Private npm Package

An application uses a private npm dependency requiring a registry token. A developer proposes:

```dockerfile
ARG NPM_TOKEN
RUN npm config set //registry.example.com/:_authToken=$NPM_TOKEN \
    && npm ci
```

**Task:** Assess exposure via ARG/history/config/cache/logs. Design `RUN --mount=type=secret,id=npmrc,target=...` with the right user/mode, a read-only token scoped to packages, and locked dependencies. Which files must never be `COPY`ed into the final stage?

**Key takeaway:** Secret mounts prevent automatic layer commits, but do not stop malicious package install scripts from reading the mount; dependency trust is still required.

### 14.3. Scenario C — A Test Job Can Delete Another Team's Images

A CI test service account has registry-wide pull and project-admin permissions; the job actually reads only `team/base@sha256:...`.

**Task:** Propose minimal scope and policy-test verification. Does "the pipeline doesn't currently call the delete API" guarantee the account cannot cause harm if leaked?

**Key takeaway:** Reduce privileges in IAM/registry rather than only editing scripts; grant pull-only solely on required resources.

### 14.4. Scenario D — `docker login` Succeeds Yet Push Is Denied

A token created for `team/api` has pull-only scope. CLI login succeeds; `docker push registry.example.com/team/api:SHA` fails with `denied`.

**Task:** Separate authentication from authorization, identify the missing action, repository path, and registry tag policy. How do you fix it with scoped push permission for a **trusted publisher** without turning the token into admin? Why withhold push from production runtime?

### 14.5. Scenario E — BuildKit Cache Exported to a Public Namespace

A pipeline builds a private image and runs:

```bash
docker buildx build \
  --cache-to type=registry,ref=registry.example.com/public/cache:main,mode=max \
  ...
```

**Task:** Which intermediate records/outputs could be exported? Why must `mode=max` be scrutinized even when BuildKit secret mounts do not enter layers automatically? How should cache refs/ACLs/trust levels be fixed and artifacts/logs inspected?

### 14.6. Scenario F — Token Rotated Yet Build Still Cache-Hits

The package registry rotated its token. `docker build` still passes and logs show the download step using cache, whereas a fresh build fails authentication.

**Task:** Why are secret contents normally excluded from BuildKit cache keys? How do you pin package versions and run a one-time uncached check confirming the new token works without putting `ARG SECRET` as a cache-buster? What evidence should be recorded?

### 14.7. Scenario G — `RUN` Cannot Read Secret Under Non-Root User

A Dockerfile switches to `USER 10001:10001` and tries to read the default `/run/secrets/npmrc` owned by root with restricted mode. The job logs `Permission denied`.

**Task:** Verify `USER`, mount target, and ownership/mode, configuring `uid/gid/mode` as supported by the frontend. Why avoid `chmod 777` or running the entire `RUN` stage as root when only one user needs read-only access?

### 14.8. Scenario H — Production Service Holds a Push Token in Secret Manager

To pull private images at deploy time, an engineer puts `REGISTRY_PUSH_TOKEN` (with namespace-wide push/delete rights) into the HTTP app's runtime environment.

**Task:** Distinguish deployment/node image-pull identity from application runtime secrets. Design a pull-only scoped credential for runtime image pulls, remove the credential from the HTTP process, and audit the image repository. If using Swarm `--with-registry-auth`, what caveats apply?

### 14.9. Scenario I — Build Uses a Private Git Context Rather Than `RUN git clone`

A pipeline runs Buildx against a remote Git context, and the Dockerfile adds:

```dockerfile
RUN --mount=type=ssh echo "ssh available"
```

The build still fails before `RUN` while fetching the context.

**Task:** Why does a `RUN` SSH mount not help preflight Git context fetching? Identify remote Git context auth mechanisms, identities/`known_hosts`/token scopes, and builder trust without embedding private SSH keys in the Dockerfile.

### 14.10. Scenario J — Engineer Assumes `docker logout` Revoked a Credential

During an incident, an engineer runs `docker logout registry.example.com` on a runner and declares the token invalidated. The token is a six-month PAT leaked in public logs.

**Task:** Distinguish clearing Docker client auth state from revoking at the issuer. Lay out containment order: revoke token, restrict log access, audit registry changes, inspect images/tags, rotate credentials, and rebuild artifacts if necessary.

### 14.11. Scenario K — GHCR Publishing Workflow Triggered by `pull_request_target`

A job with `packages: write` triggers on PRs; it checks out the PR code and invokes `docker buildx build` with the token, pushing an image.

**Task:** Identify the violated trust boundary. Why is `pull_request_target` particularly dangerous when executing untrusted PR code inside a privileged context? Propose a secret-free PR workflow and a publish job operating strictly on reviewed `main` commits with scoped permissions.

### 14.12. Scenario L — Overly Broad OIDC Issuer Trust

A cloud credential broker trusts every OIDC token from the same CI provider without restricting repository, branch, or environment, issuing production registry push tokens.

**Task:** Draft a conceptual trust policy specifying issuer, audience, repository, protected ref/environment, workflow identity, and TTL. Why does a short-lived credential still carry a huge blast radius if the claims policy allows outsiders to assume the identity?

### 14.13. Scenario M — Image Digest Pinned Yet Builder Compromised

The release pipeline pushes digest D1 with SBOM and provenance, yet the builder uses a shared Docker socket where PR code runs privileged commands on the same host.

**Task:** Why does a digest prove only byte identity, not that those bytes came from a trusted environment? Propose isolated runners/builders, protected workflows, artifact attestation/signing policy, cache trust separation, and auditing.

### 14.14. Scenario N — Pull-Only Deploy Yet Tag-Based Rollback Breaks

Production deploys `registry.example.com/team/api:stable`. That tag was updated to digest D2 while rollback needs D1. The team has only pull rights and no release ledger.

**Task:** Why does pull-only permission not solve artifact identity? How should digests, build commits, signatures/provenance, and registry retention/immutability be recorded so D1 can be rolled back accurately? If D1 was deleted by the registry, what backup/retention policy is required?

### 14.15. Scenario O — Single Package Token Shared Across Staging and Production

A build pipeline uses one year-long package token able to read all private dependencies across multiple teams, injected into every branch to save configuration effort.

**Task:** Split permissions by team/package, trust tier, and build job; shorten TTLs and use federation/rotation if supported. Weigh token-issuance overhead against the blast radius of one malicious dependency script.

## 15. Questions, Decision Tables, and Pre-Release Checklists

### 15.1. Self-Check Questions

1. What dimensions does least privilege cover in Docker CI/CD: resources, actions, duration, identity, and environment?
2. How does registry authentication differ from registry authorization?
3. Why does a successful `docker login` not guarantee `docker push` will succeed?
4. Does a token with `pull,push` on one repository imply `delete` or namespace admin permissions?
5. Why must untrusted PRs never receive publishing secrets?
6. How much does a protected branch help if a self-hosted runner shares a Docker socket with PR code?
7. Which jobs typically need registry pull-only access, and which need scoped push?
8. Should build cache repository permissions be separated from image repository permissions?
9. Why does an image digest not by itself prove a trusted builder/CI pipeline?
10. Why is `docker login -p TOKEN` unsuitable for automation handling secrets?
11. Which exposure vectors does `--password-stdin` avoid, and which does it **not** prevent?
12. How does `DOCKER_CONFIG` help isolate credentials?
13. How does a Docker credential helper differ from an inline Base64 auth entry in config?
14. Does `docker logout` revoke the token at the issuer?
15. Why are Docker daemon access and registry tokens two distinct privilege classes?
16. What risks arise from using `ARG TOKEN` / `ENV TOKEN` in a Dockerfile?
17. How does `RUN --mount=type=secret` differ from `COPY .env` in lifetime and layer visibility?
18. If code inside `RUN` intentionally copies a secret into an output file, does BuildKit stop it?
19. What does `required=true` on a secret mount test?
20. Why can excluding secret content from cache keys lead to stale cache hits?
21. How do `--secret id=...,src=...` and `--secret id=...,env=...` differ in secret source?
22. Why does `.dockerignore` not replace BuildKit secret mounts?
23. Which host-key and agent-scope controls does `RUN --mount=type=ssh` require?
24. How does a secret for fetching a remote Git context differ from a `RUN`-time Git secret?
25. Can `npm ci` expose a secret mount even if the Dockerfile mounts it in only one `RUN`?
26. What risk does Buildx cache export `mode=max` increase for intermediate outputs?
27. Do multi-stage builds automatically scrub all secrets from BuildKit caches/attestations?
28. What do GHCR `GITHUB_TOKEN` and `packages: write` restrict, and are they always a perfect per-image scope?
29. Must an OIDC federation broker/registry verify repository/ref/audience claims?
30. Why should a release job mint push tokens close to publish time?
31. How does deploying by registry digest differ from deploying by a mutable tag?
32. Should a production application retain the CI registry push token after deployment?
33. How does Swarm `--with-registry-auth` alter the path of registry credentials?
34. When encountering `401` or `insufficient_scope`, should you suspect auth failure or missing repo permissions?
35. Why does CI log masking not substitute for withholding secrets from untrusted code?
36. When a token leaks into a public image layer, are `RUN rm` or deleting the tag sufficient?
37. What evidence confirms an artifact was pushed by a trusted job from the right revision?
38. Why test both positive and negative authorization in an **authorized test repo**?
39. When images/caches are shared between PRs and releases, how do you prevent cache poisoning?
40. Under what conditions is a passing pipeline still insufficient to conclude production is safe?

### 15.2. Registry Permission Design Checklist

- [ ] Classify workloads: PR test, CI main, publisher, cache publisher, scanner, signer, staging deploy, production deploy.
- [ ] Every job has an explicit identity/service account/credential, owner, and review cycle.
- [ ] Scope **specific repositories/projects/packages**, never registry-wide by default.
- [ ] Grant `pull` only to reading jobs/deploy nodes; grant `push` only to protected publishers.
- [ ] Keep delete/admin/visibility/retention management on separate accounts and approval workflows.
- [ ] Enforce staging/production separation or an artifact promotion policy protecting releases.
- [ ] Configure separate read/write policies for cache repos; prevent untrusted PRs from overwriting trusted release caches.
- [ ] Use the shortest practical token TTLs, proper audience/issuer, and a revocation/rotation plan.
- [ ] Prefer workload identity/OIDC federation when supported by the provider with tight trust claims.
- [ ] Avoid personal user PATs/admin tokens on shared runners whenever safer options exist.
- [ ] Maintain an image digest ledger, tag immutability/retention, and audit events in the registry.
- [ ] Periodically audit to ensure no job retains permissions from retired workflows.

### 15.3. Build-Time Secret Checklist

- [ ] Separate build secrets from image registry pull/push tokens and runtime secrets.
- [ ] Grant only trusted build jobs secrets with read-only scope to the exact packages/repos.
- [ ] Use `RUN --mount=type=secret`/`--secret` or `RUN --mount=type=ssh` where appropriate.
- [ ] Verify secret ID, path, UID/GID, mode, and `required=true` with your Dockerfile frontend.
- [ ] Never use `ARG`/`ENV`/`COPY` to place real credentials into an image.
- [ ] Have `.dockerignore` exclude secret files and keep the context root small without exposing broad home/workspace paths.
- [ ] Never copy secret files, CI Docker configs, or SSH private keys into layers/artifacts.
- [ ] Ensure `RUN` commands never print/dump tokens to stdout, logs, or cache outputs.
- [ ] Evaluate dependencies and lifecycle scripts running in `RUN` steps with secret access as trusted.
- [ ] Keep secret lifetimes short, mounting them strictly in steps that use them.
- [ ] Review BuildKit cache/provenance/SBOM exports for read permissions and private data exposure.
- [ ] Never share an untrusted builder/runner with privileged tokens or the Docker socket.
- [ ] Avoid `set -x` and debug tracing around secret handling; use redaction policies as defense in depth.
- [ ] For remote Git contexts, supply auth at context fetch rather than assuming a `RUN` mount suffices.
- [ ] Include both a negative test (missing secret must fail) and a positive test (valid secret passes).

### 15.4. CI/CD and Release Promotion Checklist

- [ ] Untrusted PRs hold only read-only/test permissions and never receive production secrets.
- [ ] Publishing jobs trigger only from protected branches/tags/approved environments.
- [ ] CI workflows/actions are reviewed and pinned by version/commit hash per supply-chain policy.
- [ ] Each job has minimal permissions; never grant `id-token: write` if OIDC is unused.
- [ ] Docker login uses `--password-stdin` or an approved login action; no tokens in CLI arguments.
- [ ] `DOCKER_CONFIG`/helper/runner cleanup prevents credentials persisting across jobs.
- [ ] Docker Engine/Buildx remote builders and network paths are trusted and access-controlled.
- [ ] Publish only images built/tested/scanned at the exact revision and target platforms.
- [ ] Push tokens and private package tokens are separate credentials with distinct scopes.
- [ ] Released images record immutable digests, source commits, CI runs, and SBOM/provenance if applicable.
- [ ] Signing/attestation identity lives in a protected step, never in PR/untrusted jobs.
- [ ] Cache namespaces, drivers, and registry permissions prevent PRs from poisoning releases.
- [ ] Image pushes and cache pushes are audited, especially tag overwrites and deletions.
- [ ] Retention/rollback policies exist and worker/deploy nodes are verified able to pull images.
- [ ] Production deploys pull only approved digests, keeping runtime secrets separate from build secrets.

### 15.5. Troubleshooting and Incident Checklist

- [ ] Pinpoint failure at registry login, repo scope, BuildKit mount, private dependency, cache, or runtime pull.
- [ ] Record CI job/runner/builder identity, repository path, action, timestamp, and policy ID—never the token.
- [ ] Verify token expiration, issuer, audience, ref, and env claims against intended scope.
- [ ] Never escalate to admin or open an entire repository namespace just to bypass a `denied` error.
- [ ] Check permissions of the `RUN` user and secret mount target without chmodding world-readable.
- [ ] For `401`, distinguish an initial registry auth challenge from a post-challenge auth failure.
- [ ] For `insufficient_scope`, inspect the requested repo/action rather than guessing credentials are invalid.
- [ ] When failures occur only on a remote builder, inspect session auth, trust, network, and CAs.
- [ ] Collect evidence verifying BuildKit secrets are absent from final image/config/logs within test limits.
- [ ] If a credential leaks, revoke at the issuer/registry, audit pushes/deletions, inspect artifacts, and rebuild from trusted source.
- [ ] Re-run both positive and negative authorization tests in an authorized test environment.
- [ ] Close the incident with a change record, rollback/recovery plan, CI policy remediation, and rotation schedule.

### 15.6. Final Decision Table

| Actual Need | Recommended Permission/Mechanism | Avoid |
| --- | --- | --- |
| PR builds only public base image | Public pull/isolated build, no secrets | Admin/PAT, push token, production runner |
| Build private base image | Scoped pull credential via trusted broker/helper | Registry-wide admin token in PR |
| Install private npm/Maven dependency | Read-only package token in BuildKit secret mount | `ARG`/`ENV`/`COPY` credentials |
| Private Git clone inside `RUN` | Scoped SSH agent/secret + `known_hosts` | `COPY`ing private SSH key into image |
| Fetch private Git build context | Context-fetch auth supported by BuildKit/provider | Unrelated `RUN` SSH mount |
| Push release image | Scoped repository push from trusted publisher | Organization-wide push rights |
| Export/import registry build cache | Dedicated cache repo with ACLs and trust refs | PRs overwriting protected release cache |
| Sign or attest release | Protected signing identity/workload federation | Signing key exposed to all build jobs |
| Deploy image to staging/prod | Pull-only node/deploy identity + approved digest | Registry push token in app runtime |
| Deliver runtime DB password | Runtime secret manager/Swarm/Compose secrets | Dockerfile `ARG` or image layers |
| Token exposed | Revoke/rotate, audit artifacts, rebuild/redeploy if needed | Relying solely on `docker logout` or deleting a tag |

**Takeaway:** In Docker CI/CD, **registry credentials** govern which **repositories** a job may read/write, whereas **BuildKit secret/SSH mounts** govern which secrets a **build step** sees and for how long. Separate privileges across PR/test/publish/deploy, use short-lived properly scoped tokens, keep secrets out of `ARG/ENV/COPY`, protect runners/builders and caches, release images by **verified digests**, and grant **pull-only** access to deployment environments. Success is not merely making the pipeline "log in", but **proving every job holds only the minimum permissions needed to do its work and leaves no secrets inside build artifacts**.
