# Read, write permissions, and credential scopes

## Objectives and context

In the **Registry** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, an image is not only built on a single machine: it is also tagged, pushed to a registry, pulled onto deployment machines, and promoted as an official release artifact. Every one of those steps touches **identity**, **repository operation permissions**, and **the scope within which credentials are permitted to be used**.

Because Docker Engine, Dockerfiles, BuildKit/Buildx, and Compose often participate in the same pipeline, an overly broad token can undermine supply chain security: a deployment token that only needs pull might be able to overwrite images; a CI token that only needs to push to one repository might be able to delete multiple projects; or an appropriately scoped credential might be passed into a Dockerfile and accidentally baked into image layers. Conversely, overly restrictive settings can break `docker pull`/`push` or stop a builder from fetching base images.

### Learning outcomes

After this lesson, you will be able to:

1. Distinguish **authentication**, **authorization**, and **credential storage/transport**.
2. Read an image reference accurately—registry host, namespace, repository, tag, and digest—and identify the resource scope needed for a pull/push operation.
3. Explain the **read/pull**, **write/push**, **delete**, and **admin/manage** permission model, recognizing that exact role names and capabilities vary by registry product.
4. Understand the Registry HTTP API Bearer challenge with `realm`, `service`, and `scope` attributes, e.g., `repository:team/api:pull,push`.
5. Use `docker login --password-stdin`, `docker logout`, `DOCKER_CONFIG`, and credential helpers in ways that minimize secret exposure.
6. Design separate credentials for workstations, CI builds, release pipelines, deploy hosts, and image-pulling workloads, including Buildx and Kubernetes.
7. Investigate `401 Unauthorized`, `403 Forbidden`, `denied`, `insufficient_scope`, `404`, and `429` errors without casually inflating permissions or disabling TLS.
8. Propose least-privilege, rotation, audit, and incident-response procedures when credentials or artifacts are compromised.

> **Principle:** A successful `docker login` only proves the registry accepted the corresponding authentication method. It **does not grant push, delete, or admin permissions by default**. Actual permissions depend on registry policies, repositories, identities, and tokens issued for each request.

## 1. Which objects does a registry store and serve?

A **container registry** stores and distributes image manifests, image indexes (multi-architecture), layer blobs, and other OCI artifacts if supported. Users typically reference images with the structure:

```text
registry.example.com/team/payments-api:1.4.2
|------------------| |---------------| |---|
     registry host      repository       tag
```

Here `team/payments-api` is the **repository path**, which may contain multiple namespace segments; tag `1.4.2` is a reference name pointing to a manifest that can be changed if policy permits. A digest reference takes the form:

```text
registry.example.com/team/payments-api@sha256:<digest-hex>
```

`<digest-hex>` is a placeholder, not a valid digest to pull verbatim. A digest identifies the content of the referenced manifest/index; deploying by digest avoids tag-mutation risks after testing, though it does not replace source verification, signatures, or ensuring the registry retains the artifact.

Consider two images:

```text
registry.example.com/team/payments-api:1.4.2
registry.example.com/team/orders-api:1.4.2
```

They may share the same registry host yet belong to **two different repositories**, so an account allowed to pull `team/payments-api` is not automatically allowed to pull `team/orders-api`.

### 1.1. Registry host, repository, and tag differ in permissions

| Component | Example | Permission implication |
| --- | --- | --- |
| Registry host | `registry.example.com` | Connection target, TLS, and authentication mechanism |
| Namespace/project | `team` | Organizational unit, often attached to RBAC policies |
| Repository | `team/payments-api` | Resource where pull/push permissions are typically granted |
| Tag | `1.4.2`, `stable` | Reference name, optionally protected by dedicated rules |
| Digest | `sha256:...` | Exact content of the image/index |
| OCI artifact | SBOM, signature, attestation | May need separate read/write rights or share repository rights depending on registry |

**There is no single mandatory tag/namespace permission model across all registries.** Some products support roles per project, per repository, or immutable-tag policies; others provide different granular permissions. Always consult the documentation of the registry you operate.

### 1.2. Pulling and pushing are not the same operation

When running:

```bash
docker pull registry.example.com/team/payments-api:1.4.2
docker push registry.example.com/team/payments-api:1.4.2
```

`pull` needs to read the referenced manifest/index and layers. `push` typically needs to upload missing blobs and write manifests/tags to the repository; multi-platform builds may also push OCI image indexes, per-arch manifests, and related metadata. Therefore policies must separate read and write rights; a pull-only token cannot substitute for a publish token.

## 2. Three distinct questions: who, what can they do, and where?

### 2.1. Authentication: who are you?

**Authentication** verifies an identity or credential bearer: an account, token, service account, workload identity, or another registry-supported mechanism. The Docker CLI retrieves credentials from a credential store to participate in the authentication handshake with the registry.

For example, `docker login registry.example.com` may succeed even if the account only has **read permission on a single repository**. A registry may also allow anonymous pulls for public images without logging in; write operations generally require an issued identity.

### 2.2. Authorization: what can this identity do?

**Authorization** determines whether a specific action is permitted on a specific resource. Registries may use RBAC, ACLs, IAM policies, robot/service accounts, or project policies. Distinguish these logical permissions:

| Logical permission | Example activities | Must not be assumed |
| --- | --- | --- |
| **Read / Pull** | Read manifests/indexes and blobs, `docker pull` | Permitted to write new tags or delete images |
| **Write / Push** | Upload layers/manifests, create/update tags | Permitted to delete repositories or manage users |
| **Delete** | Delete manifests/tags via supported API or tool | Permitted to administer the entire registry |
| **Admin / Manage** | Manage repositories, policies, users, retention, or permissions | That push access alone is enough for these tasks |

Role names such as `reader`, `writer`, `maintainer`, `owner`, or `admin` **are not uniform across Docker Hub, GHCR, ECR, ACR, Harbor, Artifactory, and other registries**. For instance, some registries bundle delete into the write role, others isolate delete as a separate permission, and others block tag overwrites even when a token has push access. Never apply a single fixed role table across all products.

### 2.3. Credential scope: where do permissions apply, and for how long?

A well-defined **credential scope** should specify:

1. **Registry/tenant:** which service accepts the credential?
2. **Resource:** which project, namespace, repository, or repository pattern?
3. **Action:** pull, push, delete, or admin?
4. **Identity/boundary:** which person, robot account, or workload/pipeline uses it?
5. **Lifetime and conditions:** when does the token expire, and are there IP/workload/environment constraints?
6. **Revocability:** who can revoke it and inspect audit logs?

These are **policy dimensions** to design, not all packed into a single OCI protocol `scope` string. The token server, IAM, or registry policy decides and enforces the actual constraints.

```mermaid
flowchart LR
    I["Identity<br/>CI release job"] --> P["Registry policy"]
    Q["Request<br/>repository:team/api<br/>action: push"] --> P
    P --> D{"Sufficient rights<br/>on resource?"}
    D -- "Yes" --> ALLOW["Issue token / allow operation<br/>within approved limits"]
    D -- "No" --> DENY["Deny or grant only<br/>narrower scope"]
```

Example of **a secure design**:

```text
Credential A (deployment):
  registry: registry.example.com
  repository: team/payments-api
  actions: pull
  lifetime: short / rotated

Credential B (release CI):
  registry: registry.example.com
  repository: team/payments-api
  actions: pull,push
  lifetime: per-job or short TTL

Credential C (registry operator):
  scope: role-based administration
  usage: controlled and audited operations
```

Never use Credential C for runtime applications that only need pull. Nor should you give release pipeline tokens to every production container, because deployments do not need tag-write access.

## 3. Protocol: how does a registry respond to an auth request?

OCI Distribution / Docker Registry HTTP API commonly uses a **Bearer token authentication flow**. General sequence:

1. The Docker client calls a registry API endpoint, e.g., requesting the manifest for `team/payments-api`.
2. The registry returns `401 Unauthorized` with a `WWW-Authenticate` header naming the token service and required scope when the request lacks valid credentials.
3. The client contacts the **authentication/token service** at `realm`, presenting identity credentials if needed.
4. The token service evaluates policy and returns a short-lived token containing **granted permissions**.
5. The client retries the registry request with `Authorization: Bearer <token>`; the registry validates signature/audience/expiration/scope.

```mermaid
sequenceDiagram
    participant C as Docker client
    participant R as Registry API
    participant A as Auth/token service
    C->>R: GET /v2/team/payments-api/manifests/1.4.2
    R-->>C: 401 + WWW-Authenticate Bearer realm/service/scope
    C->>A: Request token for repository:team/payments-api:pull
    A-->>C: Token with granted permissions
    C->>R: GET manifest + Bearer token
    R-->>C: 200 manifest, or deny if lacking permissions
```

### 3.1. Reading a Bearer challenge

Illustrative header:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.registry.example.com/token",service="registry.example.com",scope="repository:team/payments-api:pull"
```

Meaning:

| Attribute | Interpretation |
| --- | --- |
| `Bearer` | Registry requires a token passed in the Authorization header |
| `realm` | Token service endpoint |
| `service` | Audience / registry service name the token is intended for |
| `scope` | Resource and action needed by the request, e.g., `repository:team/payments-api:pull` |

For push, the requested scope often looks like:

```text
repository:team/payments-api:pull,push
```

**This is the requested scope, not a guarantee the token received every one of those rights.** The token server may issue only the intersection of requested permissions and what the identity actually holds; the registry will reject operations lacking needed permissions. An initial `/v2/` request may return a challenge **without a scope**, with repository-specific scopes requested on subsequent repository calls.

### 3.2. Do not confuse login success with full scope grant

Example:

```text
robot-deploy:
  policy: pull on team/payments-api

request:
  scope=repository:team/payments-api:pull,push

effective privileges:
  pull (push not granted)
```

The client can still log in successfully or obtain a valid token, **yet push operations will be rejected**. Do not fix that by turning the deploy robot into an admin. Inspect the required action, resource, token identity, policy, and repository state.

### 3.3. Protocol and CLI details vary across registries

Products may use Bearer token services, Basic authentication, OAuth/OIDC, cloud IAM token exchange, or custom combinations. The Docker CLI is a client; final authorization conditions are determined by the registry and identity provider.

Receiving `401` does not automatically prove a wrong password: the credential may be expired, lack scope, or hit the wrong challenge/endpoint/TLS config. `403` generally indicates the request was understood but disallowed, though **exact error codes and messages vary across products**. Combine the troubleshooting table below with registry-side audit logs.

## 4. Docker CLI: secure login and credential management

### 4.1. Which credentials does `docker login` use?

For a private registry:

```bash
docker login registry.example.com
```

The Docker CLI authenticates using flows supported by the registry. Users can enter a username and matching password/token; for Docker Hub, interactive login may differ from private registries (e.g., device authorization). In CI/headless environments, use an **appropriate token and `--password-stdin`**.

Bash example with environment variables supplied by a secret manager/CI:

```bash
# REGISTRY_USER and REGISTRY_TOKEN must come from a secret management system.
# Never put real secrets into docs or source code.
set +x
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

**Never** pass tokens via `docker login -p <token>`: command-line flags can leak via shell history, process listings, CI logs, or command-auditing tools. `--password-stdin` keeps tokens out of CLI flags; however, environment variables/tokens in memory or shell logs remain sensitive data to protect. Where CI supports supplying secrets via file descriptors or a native secret store, prefer those and limit read scope.

A successful `docker login` does not prove write permission for tags. Afterward, `docker pull`/`push` is authorized per **accessed repository**; there is no standard `docker login` flag to "select `pull,push` for the whole registry" independently of provider policy.

### 4.2. Registry hostnames must be specified accurately

```bash
# Hostname, optionally with port:
docker login registry.example.com
docker login registry.example.com:5000

# Avoid passing URLs with protocol/path as the private registry login target:
# docker login https://registry.example.com/team
```

Credentials are typically looked up by registry server key, whereas the **repository path** sits inside the image reference. If you log in to `registry.example.com` yet push `registry.internal.example.com/team/app`, the CLI may treat them as **two different registry servers**, even if a proxy routes both to the same backend. Align hostnames, ports, TLS certificates, DNS, and registry mirror/proxy configs.

Docker Hub uses specialized server/credential key mappings; do not assume keys stored for Docker Hub apply verbatim to private registries.

### 4.3. Where does Docker store login info?

Normally the Docker CLI looks for configuration at:

```text
~/.docker/config.json
```

or a directory specified by `DOCKER_CONFIG` / `docker --config`. Storage behavior depends on configuration:

| Mechanism | How it works | Risks/notes |
| --- | --- | --- |
| `credsStore` | Selects a default credential helper for registry logins | Helper must be installed/initialized and OS-protected |
| `credHelpers` | Selects a helper **per registry hostname** | Hostname keys and helpers must match accurately |
| `auths` in `config.json` | May hold Base64-encoded auth data when no proper helper is configured | **Base64 is not security encryption**; never commit this file |

Illustrative **sample configuration** for a properly installed helper:

```json
{
  "credHelpers": {
    "registry.example.com": "pass"
  }
}
```

This only works if `docker-credential-pass` exists and the `pass` backend is initialized properly. On Docker Desktop, the credential store may use an integrated helper. **Do not blindly copy helper names from examples** if your environment lacks them or organizational policy uses another store.

Never share actual contents of `~/.docker/config.json`, credential helper files, or outputs containing tokens in issue trackers/chats. When diagnosing, check **whether a helper is configured** without exposing values.

### 4.4. Isolating credentials per CI job with `DOCKER_CONFIG`

A straightforward way to avoid mixing CI publish credentials with user or other-job credentials is creating a dedicated temporary Docker config directory:

```bash
#!/usr/bin/env bash
set -euo pipefail
set +x
umask 077

# These variables are supplied by CI via a secret store.
: "${REGISTRY_USER:?missing registry user}"
: "${REGISTRY_TOKEN:?missing registry token}"

ci_docker_config="$(mktemp -d)"
export DOCKER_CONFIG="$ci_docker_config"

cleanup() {
  docker logout registry.example.com >/dev/null 2>&1 || true
  # Delete only the temp directory created by this job, never ~/.docker.
  if [ -n "${ci_docker_config:-}" ] && [ -d "$ci_docker_config" ]; then
    rm -r -- "$ci_docker_config"
  fi
}
trap cleanup EXIT

printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" --password-stdin

# Next, the job executes only the operations it is authorized for.
docker info --format '{{.ServerVersion}}'
```

This is an **illustrative Linux/Bash shell template**, not a replacement for CI secret management and container sandboxing. `mktemp -d` must create a directory on an appropriate filesystem; globally configured helpers may still use stores outside `DOCKER_CONFIG`. Cleanup via `rm -r` does not guarantee physical erasure from all filesystems/snapshots; the primary aim is avoiding leaving credentials in the workspace post-job. CI runners still require isolation, filesystem encryption, and log retention policies.

`docker logout` removes local credentials for that registry under the active CLI/helper configuration; **it does not revoke a leaked token** on the provider side. Upon exposure, revoke/rotate at the issuing system.

### 4.5. Never put credentials in a Dockerfile or image

**Anti-pattern**:

```dockerfile
# DO NOT do this with real tokens.
ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=$REGISTRY_TOKEN
RUN echo "$REGISTRY_TOKEN" > /tmp/registry-token
```

`ARG`/`ENV` values, build history, caches, build logs, or `COPY`ed files can expose secrets. Deleting a file in a later layer does not reliably purge bytes from earlier layers. Docker credentials for **registry connections** should flow via Docker client/BuildKit auth mechanisms or workload identity; secrets needed inside `RUN` steps should use **BuildKit secrets** with appropriate scope, never image layers.

## 5. Designing permissions by role and artifact lifecycle

A strong registry policy starts with **who needs to perform which action on which repository**, and only then selects specific product tokens/service accounts.

### 5.1. Reference permission matrix

| Identity | Repo or scope | Minimal permissions usually needed | Do not grant merely for convenience |
| --- | --- | --- | --- |
| Individual developer | Team dev/test repos | Pull; push to dev area if required by work | Delete across all repos; registry admin |
| CI running unit/integration tests | Private base images, test dependencies | Pull | Push releases; overwrite production tags |
| CI release pipeline | Approved release output & cache repos | Pull base, push output to approved repos/namespaces | Admin; delete; write to unrelated repos |
| Deployment Docker host | Approved artifact repos | Pull | Push and delete |
| Kubernetes workload image pull | Specific image repos | Pull via `imagePullSecret`/node identity | Registry push rights |
| Scanner/SBOM job | Repos needing inspection | Pull and read relevant metadata/artifacts | Manage permissions or delete artifacts |
| Retention/cleanup job | Assigned repos | Delete per approved policy if required | Unrestricted registry-wide privileges |
| Registry operator | Assigned admin resources | Dedicated admin rights, with MFA/audit when supported | Admin tokens reused as deployment credentials |

This matrix is a **logical design**. For instance, a scanner may need extra provider metadata/artifact read permissions; a cache exporter may require pushing to a dedicated cache repository; manifest/tag deletion varies by policy. Never assign product-specific role names without checking the actual registry product.

### 5.2. Separating dev, staging, and production

Example repository layout:

```text
registry.example.com/dev/payments-api
registry.example.com/staging/payments-api
registry.example.com/prod/payments-api
```

One policy model:

- Developers push to `dev/*`, never directly to `prod/*`.
- Approved release pipelines push/copy digests to `prod/payments-api` and publish verification metadata.
- Production nodes only pull from `prod/payments-api`, with no permission to create or update tags.
- Cleanup services receive scoped delete permissions, protecting deployed digests/tags via retention and rollback policies.

Namespace structure merely expresses intent. **True isolation must be enforced via ACL/IAM policies**; naming something `prod/` creates no access control by itself.

### 5.3. Tags and digests: write permissions affect release integrity

Anyone with push access to a repository can update a tag if the registry allows mutable tags. Hence tags like `stable` or `1.4.2` do not always guarantee immutable bytes. To reduce risk:

1. Enable tag immutability/retention where supported by the registry.
2. Record and deploy by **digest** of verified images/indexes.
3. Enforce signatures, provenance, SBOMs, and supply-chain verification policies when required.
4. Restrict who can write to production repos; separate release tokens from deploy tokens.
5. Monitor push/delete/retag events and retain audit logs.

**Note:** Digests pin specific content references, yet do not guarantee the registry cannot delete the artifact, nor do they prove the artifact is safe if the build source was compromised.

### 5.4. Personal tokens, service accounts, and short-lived tokens

| Credential type | When appropriate | Recommendation |
| --- | --- | --- |
| User credential/PAT | Manual developer operations | Narrow scope, MFA when supported, never share between users |
| Robot/service-account token | Pipelines or deployment hosts | One identity per workload/function; clear owner and rotation |
| Temporary token/workload identity | CI/CD or cloud registries supporting federated auth | Short TTL, scoped to repos/actions, avoid long-lived static secrets |
| Admin/root token | Approved registry maintenance | Rare use, audited, never attached to runtimes |

If your provider supports OIDC federation or platform identity (such as a CI runner IAM role), prefer exchanging identity for **short-lived** credentials instead of storing long-lived passwords in environment variables. Service names and permissions depend on each provider; there is no single `docker login` command that configures federation across all registries.

## 6. Connecting registry credentials with BuildKit, Buildx, and CI/CD

BuildKit may need access to multiple registries within a single build:

- **Pull base images** from `FROM registry.example.com/base/runtime:...`.
- **Pull additional build contexts** or dependency artifacts if configured.
- **Push images** to a release repository when using `--push`.
- **Push/pull remote build cache** when configuring registry-backed `--cache-to`/`--cache-from`.
- **Push attestation/SBOM/signature artifacts** if the pipeline generates and exports related metadata.

Each group of operations may require rights on **different repositories**. A token with push access to `team/payments-api` does not automatically allow pulling `base/runtime` or pushing cache to `team/build-cache`.

### 6.1. Separating credentials for reading base images vs. writing release images

Suppose a Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM registry.example.com/base/runtime:1.0
COPY ./app /app
CMD ["/app"]
```

Here `registry.example.com/base/runtime:1.0` is an **illustrative image**, and `./app` must exist in the build context for the example to build. CI needs at minimum:

| Repository | Action | Purpose |
| --- | --- | --- |
| `base/runtime` | pull | Fetch base image in `FROM` |
| `team/payments-api` | push (and read if workflow requires) | Export built image |
| `team/build-cache` | pull/push per cache usage | Use registry-backed BuildKit cache |

Release command template, after **logging in with appropriate CI credentials**:

```bash
# Template only: replace registry.example.com with a real registry
# where a test repo and push permissions exist.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/payments-api:1.4.2 \
  --push .
```

`--push` requires the registry to accept writing manifests/indexes and blobs; `linux/arm64` also requires a builder with native workers, emulation, or valid cross-compilation. **A push token does not solve architecture errors**; conversely, a builder can build successfully yet have export rejected by the registry due to missing permissions.

### 6.2. Permissions for BuildKit cache must also be accounted for separately

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/build-cache:payments \
  --cache-to type=registry,ref=registry.example.com/team/build-cache:payments,mode=max \
  -t registry.example.com/team/payments-api:1.4.2 \
  --push .
```

This syntax is illustrative and requires a compatible Buildx driver/exporter and permissions on both repositories. `--cache-from` needs cache read; `--cache-to` needs cache write. Some cache backends or registries do not support all modes, so verify on actual infrastructure.

Never place caches containing unverified artifacts into a public repository just to bypass `denied` errors. Registry caches can store intermediate build outputs; never inject secrets into `RUN`/layers assuming a clean final image makes the cache safe.

### 6.3. Do remote builders automatically inherit workstation credentials?

**Never assume so.** With Buildx, registry credentials can be read from the Docker client config/credential helper and passed to BuildKit during the build session via auth forwarding, depending on driver, exporter, and backend config. However, a remote builder can also have separate network policies, CA trust, registry mirrors, IAM/workload identities, or credentials.

When builders run in Kubernetes or on remote daemons, check:

1. Which credentials is the **client** using, via `DOCKER_CONFIG`/helper or CI identity?
2. Can the **builder node** reach DNS/TLS/registry endpoints?
3. Does the **base image repository** permit pulls by that identity?
4. Does the **output/cache repository** permit pushes using the same or separate identity?
5. Could **logs/build provenance** accidentally leak credentials?

Never copy `~/.docker/config.json` from a laptop into a BuildKit image/container as a default workaround. If the infrastructure offers workload identity or secret mounts for the builder, use scoped mechanisms with clear rotation.

### 6.4. Difference between registry credentials and BuildKit secret mounts

`docker login` primarily supplies credentials for the Docker client/BuildKit to fetch or export images/artifacts via registries. By contrast, `RUN --mount=type=secret` supplies a secret **to a specific build step**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN --mount=type=secret,id=package_token,required=true \
    sh -c 'test -r /run/secrets/package_token && echo token-available'
```

This command only illustrates checking the mount; secrets must be supplied by the build environment and real values never printed. Do not mix image registry pull tokens with private package repository tokens unless required; separating secrets by backend and action limits blast radius upon exposure.

## 7. Registry permissions in Docker Compose and Kubernetes

### 7.1. Docker Compose: Compose does not inherit permissions from Dockerfile

Example service:

```yaml
services:
  api:
    image: registry.example.com/team/payments-api:1.4.2
    restart: unless-stopped
    read_only: true
```

This is a config pattern only; the image reference must exist and the deploy machine must have pull access. When running:

```bash
docker compose pull api
docker compose up -d api
```

Docker CLI/Compose needs credentials to **pull** private images on the targeted daemon. A developer's login on a personal machine does not transfer automatically to another deployment host. A `compose.yaml` file should never embed usernames/passwords/tokens, nor should tokens be added to a service's `environment:` just to pull its image.

`read_only: true` sets a policy for the **running container's root filesystem**, unrelated to **pull-only** registry permissions. A container with a read-only rootfs can still be created from an image pulled with a pull token, and can still write to mounted volumes if permitted.

### 7.2. Kubernetes: `imagePullSecrets` differ from in-Pod permissions

In Kubernetes, kubelet on each node needs permission to pull private images; it can use `imagePullSecrets`, kubelet credential provider configuration, or platform-supported identities. Example Pod spec:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-demo
spec:
  imagePullSecrets:
    - name: registry-pull
  containers:
    - name: api
      image: registry.example.com/team/payments-api:1.4.2
```

The `registry-pull` Secret must exist in the matching namespace and be provisioned via secure secret management (such as secret manager/operator integration). **Never** commit real Base64 tokens into Git manifest repositories. Depending on the platform, pull credentials can also be bound to a ServiceAccount or node identity.

`imagePullSecrets` exist for **pulling images before starting containers**. They do not grant registry push access to processes running inside the Pod. If a Pod runs tooling that needs runtime Registry API access, that is a separate requirement needing a dedicated runtime credential/identity.

### 7.3. Registry pull auth and application runtime credentials are two layers

An API service may need access to databases and external APIs after starting. DB credentials belong to a separate layer—never reuse registry tokens for them. Separate identities:

```mermaid
flowchart TB
    CI["CI builder<br/>pull base + push release"] --> REG["Container registry"]
    DEP["Deployment node/kubelet<br/>pull release"] --> REG
    REG --> IMG["OCI image"]
    DEP --> APP["Runtime container/Pod"]
    APP --> DB["Database / object storage"]
    SEC["Runtime secrets / workload identity"] --> APP
```

Never bake registry credentials, DB passwords, or CI tokens into Docker images, as images often spread beyond their initial build environment.

## 8. Hands-on: verifying pull-only and push permissions in a test repository

**Prerequisites:** Access to an HTTPS test registry, a **dedicated** test repository (never production), and two **admin-pre-created** identities/tokens: `reader` (pull-only) and `writer` (push to the test repository). Variable names are placeholders to replace with safe values from real infrastructure. If you do not have a registry supporting these role scopes, work through the **test matrix on paper**; do not stand up an unauthenticated registry or escalate permissions on a shared environment.

Never record real tokens in documentation, issue trackers, screenshots, `Dockerfile`s, or shell history. This exercise uses a small public image to illustrate the release flow; pushes must target only authorized repositories.

### Step 1 — Define the target and granted permissions

```bash
# Bash on learner machine; values below MUST be replaced with a
# test registry/repo authorized by your administrator.
REGISTRY=registry.example.com
REPO=training/registry-permissions
TAG="lab-$(date +%Y%m%d%H%M%S)-${RANDOM}"
IMAGE="$REGISTRY/$REPO:$TAG"

docker context show
docker version
printf 'Test image: %s\n' "$IMAGE"
```

Before pushing, confirm the repository exists/is managed under test policies and that the reader/writer tokens are actually scoped to this repository. Never run against production repos or `latest`/`stable` tags that other systems might watch.

### Step 2 — Prepare a test image without baking secrets into it

```bash
# Pull from public Docker Hub if environment permits.
docker pull alpine:3.22

# Retag to the test repository; does not alter image contents.
docker tag alpine:3.22 "$IMAGE"
docker image inspect "$IMAGE" --format '{{.Id}}'
```

No Dockerfile with tokens is needed. `tag` only creates an extra local reference without pushing to the registry.

### Step 3 — Log in as writer using a separate Docker config and push

Assuming `WRITER_USER`/`WRITER_TOKEN` are supplied securely by a secret management system:

```bash
set +x
umask 077
writer_cfg="$(mktemp -d)"

printf '%s' "$WRITER_TOKEN" |
  docker --config "$writer_cfg" login "$REGISTRY" \
    --username "$WRITER_USER" --password-stdin

docker --config "$writer_cfg" push "$IMAGE"
```

A successful push proves the credential has write capability **for that specific operation on the test repository at check time**; it does not prove push rights to other repos, delete rights, or admin rights.

### Step 4 — Log in separately as reader and verify pull

With pre-supplied `READER_USER`/`READER_TOKEN`:

```bash
reader_cfg="$(mktemp -d)"
printf '%s' "$READER_TOKEN" |
  docker --config "$reader_cfg" login "$REGISTRY" \
    --username "$READER_USER" --password-stdin

# Remove only the local test tag so pull must fetch from the registry.
docker image rm "$IMAGE"
docker --config "$reader_cfg" pull "$IMAGE"
```

Expected outcome: reader pulls successfully without needing push permission. If the local image is still referenced by containers or other manifests, `docker image rm` may fail; handle on a test host and **never** use `--force` just to finish a lab on a shared daemon.

### Step 5 — Controlled negative test of push permission

Only within the authorized test repository, create a separate canary tag:

```bash
DENY_TAG="${TAG}-reader-should-not-push"
DENY_IMAGE="$REGISTRY/$REPO:$DENY_TAG"
docker tag "$IMAGE" "$DENY_IMAGE"

# Expect denied/insufficient_scope error with read-only token.
if docker --config "$reader_cfg" push "$DENY_IMAGE"; then
  echo "WARNING: reader could push — must re-check ACL/IAM"
else
  echo "PASS: reader cannot push to test repo"
fi
```

If the push **unexpectedly succeeds**, do not treat that as passing: the reader policy may be overly broad or pointing to the wrong identity, and the canary tag may now exist in the test repository. Record the event, tighten permissions, and clean up the canary tag per test repository procedure. **Never run negative tests against production repositories.**

Note: push errors can also stem from network issues, expired tokens, tag policies, or other limits; only conclude "reader blocked due to insufficient permissions" when backed by server/audit logs or verified policy.

### Step 6 — Verify manifest and clean up test credentials

If the test repository supports standard APIs and matching credentials, inspect the pushed manifest/index:

```bash
docker --config "$reader_cfg" buildx imagetools inspect "$IMAGE"
```

After the lab:

```bash
docker --config "$reader_cfg" logout "$REGISTRY"
docker --config "$writer_cfg" logout "$REGISTRY"

# Delete only config directories created by the lab, once path is verified.
if [ -n "${reader_cfg:-}" ] && [ -d "$reader_cfg" ]; then rm -r -- "$reader_cfg"; fi
if [ -n "${writer_cfg:-}" ] && [ -d "$writer_cfg" ]; then rm -r -- "$writer_cfg"; fi

# Clean up local references created by the lab if no longer used.
docker image rm "$DENY_IMAGE" "$IMAGE"
```

Before running this exercise, administrators should have a policy-compliant way to remove test tags; deleting local references **does not remove artifacts pushed to the registry**. If dedicated tokens were issued for the lab, revoke/expire them afterward. The cleanup steps above do not guarantee wiping every credential trace from shells/sessions/CI; prefer short-TTL tokens and hardened hosts.

## 9. Analyzing login, pull, and push errors along proper boundaries

When registry operations fail, distinguish **wrong image name**, **unreachable registry**, **invalid credentials**, **insufficient permissions**, and **tag/repository policies**. Each requires a very different fix.

| Symptom / message | Possibilities to check | Investigation path |
| --- | --- | --- |
| `unauthorized: authentication required` | Missing valid credential, expired token, wrong hostname, or private repo | Confirm host and identity; login via stdin; check pull policy |
| `401 Unauthorized` | Normal Bearer challenge or failed authentication | Read `WWW-Authenticate` without secrets; inspect realm/service |
| `403 Forbidden` | Identity disallowed; policy or proxy blocking | Inspect action/resource scopes and audit logs |
| `denied: requested access to the resource is denied` | Missing push/pull permission, wrong repo, or repo not yet created per policy | Compare image reference and repository ACL |
| `insufficient_scope` | Token lacks required action/resource | Identify `repository:<path>:<action>` and effective rights |
| `manifest unknown` / `404` | Tag/digest missing, wrong repo/arch, or registry hides existence | Check tag, manifest/index, repository, and access |
| `429 Too Many Requests` | Rate limit, quota, or registry policy | Check quota/token, backoff, and caching; do not blindly raise privileges |
| `x509: certificate signed by unknown authority` | Registry certificate/CA trust misconfigured | Configure CA trust on appropriate client/daemon/builder |
| `server gave HTTP response to HTTPS client` | Endpoint/proxy configured for HTTP while client expects HTTPS | Check URL, reverse proxy, and TLS termination |
| Login succeeds yet push fails | Pull-only token or tag-overwrite protection policy | Test on approved test repo/tag, check server audit |
| Can pull repo A yet not repo B | Different repository ACLs | Check identity and permissions per repo |
| Build succeeds yet `--push` fails | BuildKit can build, exporter lacks write permission | Check output repo, cache repo, token expiration, and network |
| Worker fails pulling private base in Buildx | Missing builder/client auth session or network/CA | Check client credentials and BuildKit endpoint |
| CI pulls fine, production node cannot pull | CI credentials not provisioned to deploy node/kubelet | Provision separate pull-only identity for deployment |
| Credentials work on laptop, fail on server | Different Docker context, registry host, helper, or config | Compare endpoints, `DOCKER_CONFIG`, repo scopes, and TLS |
| Cannot delete tag/manifest | Role lacks delete or API/product unsupported | Check delete/retention policy; do not use admin casually |

### 9.1. Using observation commands before altering permissions

```bash
docker context show
docker version
docker info --format '{{.Name}} / {{.ServerVersion}}'
docker image ls

# With a private registry and real tag (given appropriate permissions):
docker buildx imagetools inspect \
  registry.example.com/team/payments-api:1.4.2
```

These commands do not prove the entire ACL, yet identify which daemon and image reference are active. `imagetools inspect` queries the registry (needing connectivity and read access if private), and is not a token management tool.

You can observe a Bearer challenge **without sending credentials**:

```bash
# Template against an authorized HTTPS test registry.
# Never add an Authorization header or real token to this command.
curl -sS -D - -o /dev/null \
  -H 'Accept: application/vnd.oci.image.manifest.v1+json' \
  "https://registry.example.com/v2/team/payments-api/manifests/1.4.2"
```

For private repositories, you may see `401` and `WWW-Authenticate`. For public repositories, responses may be `200`/`404` or something else; never assume every registry returns identical headers to the example. **Never log requests/responses containing real `Authorization` headers or tokens** when enabling HTTP debugging.

### 9.2. Root-cause determination workflow

```mermaid
flowchart TD
    A["Pull/push denied"] --> B["Confirm registry host,<br/>repo, tag/digest, Docker context"]
    B --> C{"TLS/DNS/network<br/>healthy?"}
    C -- "No" --> D["Fix DNS, CA trust, proxy,<br/>endpoint — never disable TLS"]
    C -- "Yes" --> E{"Identity/token<br/>valid?"}
    E -- "No" --> F["Check helper, login,<br/>TTL, revoke/rotation"]
    E -- "Yes" --> G{"Action granted<br/>on this repository?"}
    G -- "No" --> H["Adjust policy via least privilege,<br/>no default admin"]
    G -- "Yes" --> I["Check tag immutability,<br/>quota, manifest, registry logs"]
    D --> J["Re-run minimal test<br/>on test repo and record audit"]
    F --> J
    H --> J
    I --> J
```

### 9.3. Why not "fix" errors using an insecure registry?

Docker Engine supports an **insecure registries** option for limited environments, yet using it to skip TLS verification leaves clients vulnerable to endpoint spoofing or credential theft in transit. For internal registries, prefer proper HTTPS, CA trust, and certificate chains for the Docker daemon/client/builder.

If the error occurs only in Docker Desktop, remote BuildKit, or Kubernetes, check certificate trust **on the component actually connecting to the registry**, not only in a developer's shell. Disabling TLS verification or downgrading a private registry to HTTP is not a standard production fix.

## 10. Responding to leaked credentials or overwritten images

When a PAT/robot token/CI secret is suspected leaked, `docker logout` only clears the credential copy **in the current CLI environment**. Copies in logs, screenshots, image layers, CI caches, or other machines may remain.

An incident response workflow can include:

1. **Isolate:** pause pipelines using the suspected leaked credential and block risky write operations if needed.
2. **Revoke at source:** disable the token at the registry/identity provider—not just logout.
3. **Rotate:** create new credentials with narrower scope and shorter TTL; update secret stores/CI/deployments in a controlled order.
4. **Audit:** inspect who pulled/pushed/deleted, which repositories and timestamps, and which tags/digests changed.
5. **Verify artifacts:** cross-check approved release digests, signatures/provenance, and running host/node states.
6. **Recover:** republish images from verified sources if needed, protect tags, or pin digests prior to rollout.
7. **Prevent recurrence:** review permissions, log masking, helpers, secret scopes, approval gates, and immutable tag policies.

Do not assume deleting a tag immediately removes all blobs from storage: registries have their own garbage collection/retention mechanics. When investigating a supply-chain compromise, preserve evidence before cleaning up suspected artifacts.

### 10.1. Classifying impact by scope

| Leaked token | Potential impact | Primary response |
| --- | --- | --- |
| Pull-only for one repository | Exposes private images/layers if attacker gains access | Revoke, assess sensitive data inside images, audit access |
| Push to dev repo | Can add or replace tags in dev repo | Revoke, inspect manifests/digests, prevent consuming untrusted artifacts |
| Push to production repo | Can inject unapproved artifacts into deployment flow | Freeze releases, perform full audit, verify rollouts/rollbacks |
| Delete repository or retention | Can break pull or rollback availability | Revoke, inspect backups/replication, and restore |
| Registry admin | Can alter users/policies and escalate privileges | System-level incident response, investigate policy changes and all related credentials |

Even a **pull-only** token carries risk if images hold proprietary code or accidentally baked-in secrets. Narrow scope shrinks the *blast radius*; it does not render a credential leak harmless.

## 11. Applied exercises

### Exercise A — Designing permissions for a two-environment system

A team has `registry.example.com/dev/billing` and `registry.example.com/prod/billing`. Developers build test images; release CI publishes approved builds; production nodes pull images for deployment. Propose permissions for each identity:

- Developers can pull base images and push to the dev repo.
- Release CI can pull appropriate base/dev repos and push to the prod repo.
- Production nodes only pull from the prod repo.
- Registry operators hold management rights, yet operator credentials are never used in CI.

Explain why digests should be used and critical release tags protected, even though the CI account has push access.

### Exercise B — Distinguishing `docker login` vs. `docker push` errors

Given hypothetical logs:

```text
Login Succeeded
The push refers to repository [registry.example.com/team/orders-api]
denied: requested access to the resource is denied
```

Propose at least four hypotheses: pull-only credential, write scope granted to another repo, repo/tag blocked by policy, or hostname/namespace in the image reference differs from intent. Identify what evidence from image references, registry policies, and audit logs distinguishes them. Do not propose granting admin permissions immediately.

### Exercise C — Reading a Bearer challenge

```http
WWW-Authenticate: Bearer realm="https://auth.example.com/token",service="registry.example.com",scope="repository:team/app:pull,push"
```

Identify the token service, audience, resource, and actions **being requested**. If the actual identity only holds `pull`, will the token necessarily be granted `push`? Why might a pull succeed while a push fails?

### Exercise D — Buildx credential scope

A Dockerfile pulls a base image from `base/runtime`. A Buildx job publishes to `prod/api` and exports cache to `cache/api`. List minimal logical permissions on each repository, design short-lived per-job token delivery, sketch a temporary `DOCKER_CONFIG`, and explain why a secret in `RUN --mount=type=secret` is not identical to Buildx registry authentication.

### Exercise E — Kubernetes pull-only

A Pod references `registry.example.com/prod/api@sha256:<digest>` yet enters `ImagePullBackOff`. Distinguish: Secret missing in namespace, identity lacking pull, expired token, wrong repository/digest, DNS/TLS, or node lacking network connectivity. Explain why you should not use a token with push access to "rescue" every situation.

### Self-assessment rubric

| Criterion | Evidence of mastery |
| --- | --- |
| Distinguish authentication/authorization | Explain why login success does not guarantee push |
| Read repository scopes | Accurately read `repository:team/app:pull,push` |
| Design least privilege | Separate identities for build, release, deploy, and admin |
| Protect credentials | Use `--password-stdin`, helpers/`DOCKER_CONFIG`, never commit `config.json` |
| Separate environments | Never reuse workstation credentials on kubelet/production nodes |
| Control tags/digests | Understand mutable tags, digests, and release policies |
| Troubleshoot errors | Distinguish network/TLS, tokens, ACLs, and tag policies |
| Incident response | Know logout differs from revoke, plus rotation/auditing |

## 12. Key takeaways

**Authentication** proves identity; **authorization** governs pull/push/delete/admin on specific resources; **credential scope** bounds those permissions by registry, repository, action, lifetime, and conditions. `docker login` neither grants permissions by itself nor protects tokens from storage or leakage in other environments.

To build reliable Docker pipelines, CI only needs read access to base images and write access to assigned release/cache repositories, whereas deployment nodes, Compose hosts, and kubelets usually only need pull. Never move credentials arbitrarily across environments. Use TLS, credential helpers or isolated Docker configs, short-lived tokens, tag/digest policies, and audit logs to protect the supply chain.

When pull/push fails, verify **exact registry and repository, identity, action, token validity, TLS, and artifact state** before expanding permissions. This resolves incidents with evidence while avoiding widening damage if credentials are ever exposed.

## References

- [Docker Docs — `docker login`](https://docs.docker.com/reference/cli/docker/login/): logging in, `--password-stdin`, credential stores, and Docker Hub.
- [Docker Docs — `docker logout`](https://docs.docker.com/reference/cli/docker/logout/): removing local login credentials.
- [Docker Docs — `docker image pull`](https://docs.docker.com/reference/cli/docker/image/pull/) and [`docker image push`](https://docs.docker.com/reference/cli/docker/image/push/): pulling/pushing image references and registries.
- [Docker Docs — `docker buildx build`](https://docs.docker.com/reference/cli/docker/buildx/build/): `--push` exporter, cache-to/from, target platforms, and BuildKit.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): distinguishing build-stage secret mounts from credentials inside images.
- [Docker Docs — `docker buildx imagetools inspect`](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspecting image indexes/manifests on registries.
- [Docker Distribution — Token authentication specification](https://distribution.github.io/distribution/spec/auth/token/): `WWW-Authenticate`, token service, and repository scopes.
- [Docker Distribution — Registry HTTP API V2](https://distribution.github.io/distribution/spec/api/): manifest/blob access protocol and error codes.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): pull/push model, artifacts, and Distribution standard.
- [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): `imagePullSecrets`, private registries, and kubelet credentials.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): daemon access, TLS, and securing Docker infrastructure.
