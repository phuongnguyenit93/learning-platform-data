# Docker Hub and private registries in the image distribution flow

## Learning objectives

After this lesson, you will be able to:

- Explain the role of a **container registry** in the **build → test → release → deploy** chain, distinguishing the registry from Docker Engine, image store, and running containers.
- Distinguish Docker Hub, self-hosted registries, and managed private registry services; identify when namespaces, repositories, tags, digests, access permissions, and storage policies apply.
- Use `docker login`, `docker tag`, `docker push`, `docker pull`, and `docker image inspect` with the right targets, avoiding confusing locally existing images with published images.
- Understand manifests, image indexes, layer blobs, and the difference between **mutable tags** and **content-identifying digests**.
- Deliver images from CI/CD to Docker Hub or a private registry, verify digests/platforms, and configure runtime pulls following the principle of least privilege.
- Practice hands-on with a registry running on **localhost dedicated to the lab**, without using unauthenticated HTTP configurations for production operations.
- Diagnose authentication errors, missing permissions, missing tags, TLS errors, wrong registry hostnames, pull rate limits, and platform differences.

## 1. Where does the registry sit in container distribution architecture?

A Dockerfile describes how to create an image. BuildKit produces the build result. A **registry** acts as the **storage and distribution** hub for container image objects over the network. Docker Engine on deployment machines can pull images from the registry and then create containers to run applications.

~~~mermaid
flowchart LR
    A["Developer / Git repository"] --> B["CI: build and test"]
    B --> C["Image with tag/digest<br/>is pushed"]
    C --> D["Docker Hub or<br/>private registry"]
    D -->|"pull"| E["Staging Docker Engine"]
    D -->|"pull"| F["Production Docker Engine"]
    E --> G["Staging container<br/>smoke test"]
    F --> H["Production container<br/>live application"]
~~~

A registry **does not run application processes**: it distributes images. Docker Engine fetches the required image components and creates containers from its local image store. A system may use multiple registries: Docker Hub for public base images, and a private registry for organizational artifacts.

Three types of objects must be kept separate:

| Object | Where does it live? | Role |
| --- | --- | --- |
| **Image in registry** | Registry endpoint, repository/tag or digest | Distribution source between CI and deployment hosts. |
| **Image in Docker Engine** | Image store of a specific daemon | Used to create containers on that daemon. |
| **Running container** | Docker Engine/runtime on host | Actual running process, network, mounts, and runtime state. |

A `docker build -t team/api:1.0 .` command **does not automatically push** the image; `docker push` **does not automatically start** containers; `docker pull` **does not automatically update** running containers. Separating each step helps locate deployment issues faster.

## 2. What does a registry actually store?

Under the OCI/Docker Distribution model, a registry serves image-related objects:

- **Repository:** logical name holding versions/references of an image, such as `team/api`.
- **Tag:** mutable reference name, such as `1.4.2`, `staging`, or `latest`.
- **Manifest:** describes the image configuration and layer blobs needed for a single image.
- **Image index (manifest list):** collection of multiple manifests, commonly used when publishing for multiple CPU architectures.
- **Blobs:** content-addressed data such as compressed layers or image configuration.
- **Digest:** content hash of a manifest/index/blob object, usually formatted as `sha256:...`.

~~~mermaid
flowchart TD
    T["registry.example.org/team/api:1.4.2"] --> I["OCI image index<br/>if multi-platform"]
    I --> A["Manifest linux/amd64"]
    I --> B["Manifest linux/arm64"]
    A --> C["amd64 config + layer blobs"]
    B --> D["arm64 config + layer blobs"]
    C --> E["Container on amd64 server"]
    D --> F["Container on arm64 server"]
~~~

A single-platform image can also be referenced **directly by manifest**, without necessarily having an image index. During pull, the registry and client coordinate to select the manifest matching the target platform; blobs already present in the image store do not need to be re-downloaded.

### Tag, digest, and image ID are not the same

| Value | Example representation | What it tells you |
| --- | --- | --- |
| **Tag** | `team/api:1.4.2` | Version name managed by the publisher; can be repointed to different content. |
| **Repository digest** | `team/api@sha256:<digest>` | Reference to a registry object by digest; replace the placeholder with a real value. |
| **Image ID** | `.Id` value in `docker image inspect` | Usually the hash of the image config; does not necessarily equal the manifest/index digest. |
| **Layer DiffID** | Value in `.RootFS.Layers` | Hash of the uncompressed filesystem layer, different from the compressed blob digest on the registry. |

**Do not assume `latest` is definitely the newest version**: it is just the default tag when you omit one. **Do not treat a digest as a publisher signature**: a digest pins content, but does not by itself guarantee an image is free of CVEs, malware, or secrets.

## 3. What is Docker Hub? When to use it?

**Docker Hub** is a registry service provided by Docker supporting public and private repositories based on permissions/accounts. It is a common source for many images like `alpine`, `nginx`, and `python`, including Docker Official Images.

Common tasks performed with Docker Hub:

1. Pull base images to build Dockerfiles.
2. Push application images built by your team to repositories under an account/organization.
3. Manage tags, visibility, collaborators/teams/roles, and push/pull permissions.
4. Distribute images to CI/CD, developers, and deployment systems.

### Repository structure on Docker Hub

~~~text
docker.io/library/alpine:3.21
docker.io/organization-name/api:1.4.2
~~~

For `alpine:3.21`, Docker CLI normally implies Docker Hub as the registry and the official `library` namespace. For organizational images, the namespace must match an authorized account or organization.

**Creating a repository on Docker Hub** requires an authorized account. Typically you choose the namespace, repository name, and **public/private** level before pushing. Pushing with an invented name does not automatically grant ownership of that namespace.

### What do public and private mean?

| Aspect | Public repository | Private repository |
| --- | --- | --- |
| Discoverability and pull | Usually anyone can access per service policy. | Requires granted identity/permissions. |
| Use cases | Common base images, open-source projects. | Internal images or unreleased builds. |
| Push | Only authorized users/agents with write access. | Only authorized users/agents with write access. |
| Content security | Does **not** guarantee a clean image just because it is official/public. | Does **not** guarantee a clean image just because it is private. |

Permissions, usage limits, and repository quotas may vary by service plan. When running high-volume CI, consult current Docker Hub policies rather than hardcoding a quota in internal docs.

### Rate limits differ from login errors

Docker Hub enforces **pull rate limits** and abuse-prevention controls. An HTTP `429` error may indicate an exceeded limit; messages and accounting depend on limit type and account/IP conditions. Causes that must not be conflated:

- `401 Unauthorized` or `denied`: missing/invalid authentication or missing permissions.
- `429 Too Many Requests`: exceeded request/pull rate limits or throttling.
- `manifest unknown`: tag/digest not found in the repository.

Make CI resilient by authenticating properly, managing caches/pulls, using approved image mirrors, and monitoring pull counts. **Do not try to evade limits via repeated anonymous pulls or rotating IPs in bulk.**

## 4. What forms can a private registry take?

A "private registry" does not have to be a self-hosted container. There are three main deployment models:

| Model | General example | Benefits | Responsibilities to account for |
| --- | --- | --- | --- |
| **Docker Hub private repository** | Private repositories inside Docker Hub | No self-managed registry server; shares the Hub ecosystem. | Permissions, service plan, data policies, and network path to Hub. |
| **Managed registry** | Registry services operated by cloud/SCM providers | Often integrates IAM, auditing, replication, and retention policies. | Cloud permissions, costs, private networking, quotas, and provider digest/retention semantics. |
| **Self-hosted OCI Distribution registry** | Registry running on your organization's own infrastructure | Full control over data storage location, network, and operational policies. | TLS, authentication, storage, backup, HA, GC, monitoring, and upgrades. |

Some container management platforms also provide image scanning UIs, project/team organization, RBAC, signing, and promotion. **Whether those features exist depends on the product**, not every registry server by default.

### Choosing a registry type by need

- **Small projects or learning:** Docker Hub or a local registry to understand push/pull mechanics.
- **Organizations with multiple environments:** a managed registry integrating identity, networking, and auditing usually reduces administrative burden.
- **Systems with data residency, air-gap, or internal policy constraints:** consider a controlled self-hosted registry / registry mirror, while budgeting for security and availability.

Do not self-host merely "to avoid depending on Docker Hub" while neglecting backups, certificate rotation, access control, and monitoring.

## 5. Reading image references correctly: registry, namespace, repository, tag

Common forms:

~~~text
[registry-host[:port]/][namespace/]repository[:tag]
[registry-host[:port]/][namespace/]repository@sha256:<actual-digest>
~~~

Examples:

~~~text
alpine:3.21
docker.io/library/alpine:3.21
myorg/api:1.4.2
registry.example.org/team/api:1.4.2
registry.example.org:5443/team/api@sha256:<actual-digest>
localhost:5055/course/alpine:3.21
~~~

`registry.example.org` and values inside `<...>` are only **placeholders**, not real live addresses or digests.

**Registry names in the CLI are hostnames (optionally with port), without `https://` in front.** For `docker login`, pass **server hostname[:port]**, without appending the repository path; Docker Hub-specific legacy exceptions may appear in certain credential configs.

A reference without a specified registry usually goes to Docker Hub. Do not mistake `myorg/api` for a registry host named `myorg`; that is a namespace/repository on Hub. To target a private registry, specify an unambiguous hostname like `registry.example.org/team/api`.

### Registry port is not application port

In `registry.example.org:5443/team/api:1.4.2`:

- `5443` is the API port of the **registry server**.
- `1.4.2` is the **image tag**, not a port number.
- After pulling, the application container may listen on a completely different port, such as 8080.

## 6. Release flow: build → tag → login → push → verify

Suppose the organization has provided Docker Hub namespace `myorg` and repository `api`. After testing the Dockerfile:

~~~bash
# Build on an authorized Docker Engine/builder
docker build -t myorg/api:1.4.2 .

# Inspect the newly built image
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' myorg/api:1.4.2
~~~

Building with a tag does not make the image appear on Hub. Publishing requires push permission. The commands below are an **example workflow**; do not run them verbatim against someone else's namespace:

~~~bash
# Log in to Docker Hub with an authorized account
docker login

# Publish the built image to your organization's repository
docker push myorg/api:1.4.2
~~~

Before a real push, CI/CD should complete tests, scans, and provenance checks per policy. Push is a **write operation to the registry**, not a read-only action.

### If built under a different local name

~~~bash
# Locally built image: api:ci-test
docker image tag api:ci-test myorg/api:1.4.2
docker image ls api
docker image ls myorg/api
docker push myorg/api:1.4.2
~~~

`docker image tag` creates **another local reference** to an existing image; it does not copy filesystem layers, modify image contents, or push. The full name `myorg/api:1.4.2` directs `docker push` to the matching repository on Docker Hub.

### Checking whether the push actually succeeded

After pushing, do not rely solely on `docker image ls`. That inspects the local image store, **not the registry**. You can use:

~~~bash
# For an actually pushed repository/tag
docker buildx imagetools inspect myorg/api:1.4.2
~~~

Verify that the tag/repository is right, the registry returns a digest, and the expected manifests/platforms exist. For private access setups, querying the registry may require authentication.

## 7. `docker login`, credential helpers, and least privilege

`docker login [SERVER]` authenticates the Docker CLI to a registry. Calling `docker login` without a server defaults to Docker Hub; interactive flows may vary by CLI version and supported sign-in methods.

For private registries:

~~~bash
docker login registry.example.org
docker login registry.example.org:5443
~~~

Do not use `docker login https://registry.example.org/team/api` because the command expects a server hostname/port, **not a repository URL**.

### CI using tokens via pipeline secret mechanisms

Bash example when CI supplies two environment variables from a secret store:

~~~bash
# DOCKERHUB_USER and DOCKERHUB_TOKEN must be supplied by the CI secret store.
# Never hardcode tokens in scripts or commit them to Git.
printf '%s' "$DOCKERHUB_TOKEN" |
  docker login --username "$DOCKERHUB_USER" --password-stdin
~~~

`--password-stdin` avoids passing tokens directly as command-line arguments and leaking them into history. It **does not mean credentials can never leak**: prevent printing variables to logs, restrict secret store permissions, limit token lifetime/scope, and harden runners.

On Docker Desktop, credentials are typically managed via the OS keychain. On other hosts, prefer a **credential helper/store** instead of storing Base64 in `~/.docker/config.json`: Base64 is not security encryption.

~~~bash
# Log out when the session is no longer needed on that host
docker logout registry.example.org
~~~

`docker logout` does not delete pushed images and does not revoke tokens at the provider. If a token is exposed, **revoke/rotate credentials** in the token-issuing system and assess affected permissions.

### Separating push and pull permissions

| Actor | Typical permissions | Do not grant unless needed |
| --- | --- | --- |
| Developer | Pull approved base/application images, push to development branches/repositories if authorized. | Full registry admin rights and deleting production images. |
| CI build/release | Push images to approved repositories/tags, read base images. | Non-expiring personal tokens, delete permissions across all repositories. |
| Staging host | Pull staging/release images needed to run. | Push or registry admin permissions. |
| Production host | Pull verified release images. | Build/push permissions and tag overwriting. |
| Registry administrator | Manage access, storage, retention, and backups. | Using admin credentials for everyday workloads. |

Each provider supports different role/scope models. The key is designing **least privilege** for both CI and runtime.

## 8. Pulling images and inspecting on the deployment machine

On the target deployment Docker Engine:

~~~bash
# Pull the exact released repository/tag
docker pull myorg/api:1.4.2

# Inspect references, image ID, OS, and architecture
docker image ls myorg/api
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' myorg/api:1.4.2
docker image inspect --format 'DIGESTS={{json .RepoDigests}}' myorg/api:1.4.2
~~~

If the image is private, the host/agent must have matching registry permissions. Pulling only guarantees **the image can be fetched**, not that the container runs healthily.

### Pinning images by digest for reproducible releases

After verifying the actual digest from the registry:

~~~text
registry.example.org/team/api@sha256:<actual-digest>
~~~

Referencing by digest prevents tag drift between testing and deployment. However:

- A digest **does not by itself prove an image is trustworthy**.
- Digest pinning requires **proactive updates** when patches arrive.
- With multi-platform images, know whether the digest references an **image index** or a **single-platform manifest**.
- The registry must also retain the object by digest; retention/GC may make the object unavailable.

In production, record the image index digest in release records, combined with per-platform verification and signature/provenance checks per policy.

## 9. Registry, Docker context, and where images are actually stored

If the Docker CLI points to a remote Engine:

~~~bash
docker context show
docker context ls

# Example: run only if a staging context exists and you are authorized:
docker --context staging pull myorg/api:1.4.2
docker --context staging image ls myorg/api
~~~

The image is pulled into the image store of the **Docker Engine selected by the `staging` context**, not onto your laptop. `docker image ls` on the local context may not show that tag.

When building with Buildx:

- A `docker-container` builder may keep results only in BuildKit cache if no exporter is selected.
- `docker buildx build --load` loads the image into the appropriate target Docker Engine as supported by the backend.
- `docker buildx build --push` sends the image to the registry, and **does not automatically load the image locally**.

In a pipeline, distinguish **build success**, **registry push success**, and **pull/run success on deployment nodes**.

## 10. Multi-platform images in a registry

A single release tag can serve both AMD64 and ARM64:

~~~bash
# Pattern for CI with valid builder, registry, and push permissions.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.org/team/api:1.4.2 \
  --push \
  .
~~~

When the Dockerfile and builder support both architectures, the registry stores an **image index** pointing to each platform's manifest. Inspect:

~~~bash
docker buildx imagetools inspect registry.example.org/team/api:1.4.2
~~~

**Key points to remember:**

- `--platform` specifies targets; it does not recompile binaries `COPY`ed from the host for the wrong architecture.
- Having an ARM64 manifest in the registry does not prove the program inside runs successfully on ARM64.
- Docker Engine using the classic image store has limitations loading multi-platform images locally; `--push` is the common release flow for indexes.
- Attestation/SBOM descriptors sometimes appear with platform `unknown/unknown`; distinguish metadata from runnable manifests.

Proper verification compares **index digest, platform manifests, SBOM/provenance, and smoke tests** on representative nodes of each architecture.

## 11. Hands-on: setting up a local registry, pushing, and pulling back

This lab illustrates the full flow **Docker Hub → local image store → localhost private registry → local image store → container**. No Docker Hub account with push access is needed; we only pull a public image.

**Prerequisites:** Docker Engine running **Linux containers on your local lab machine**, permission to pull `registry:3` and `alpine:3.21`, and host port `5055` available. Docker Desktop can work depending on its port-forwarding/backend setup; with a **remote Docker context**, `localhost` may not point to the host you expect. Run only on a lab machine you manage.

### Step 1 — Confirm Engine and avoid colliding with existing resources

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker ps -a --filter name=registry005-lab
docker volume ls --filter name=registry005-data
~~~

If a container or volume with this name **already exists and was not created by you for this lab**, choose different names for all examples. Never delete someone else's existing resources.

### Step 2 — Create a volume for registry data

~~~bash
docker volume create registry005-data
~~~

The registry needs to store manifests and layer blobs. A volume keeps data **independent of the registry container's writable layer**. In production, you also need to design the storage backend, backups, consistency, capacity, and recovery procedures.

### Step 3 — Run a self-hosted registry on localhost

~~~bash
docker run -d \
  --name registry005-lab \
  --publish 127.0.0.1:5055:5000 \
  --mount type=volume,source=registry005-data,target=/var/lib/registry \
  -e OTEL_TRACES_EXPORTER=none \
  registry:3
~~~

Explanation:

- The `registry:3` image runs the **CNCF Distribution registry server**.
- The registry container listens on port 5000; the host exposes port 5055 on loopback `127.0.0.1`.
- Volume `registry005-data` holds the lab's metadata/blobs.
- `OTEL_TRACES_EXPORTER=none` disables the image's default trace export when no collector is needed in the lab.

This is an **HTTP registry with no authentication configured**, **suitable only for loopback testing**. Never change `127.0.0.1` to `0.0.0.0` to expose it to a LAN or the Internet. Production strictly requires TLS, identity/authorization, and proper firewall/network controls.

### Step 4 — Verify the registry is ready

~~~bash
docker ps --filter name=registry005-lab
docker logs --tail 30 registry005-lab

# If curl is available, test Registry API V2.
curl -i http://127.0.0.1:5055/v2/
~~~

Registry API V2 exposes `/v2/`; for an unauthenticated lab registry, a `200 OK` response indicates the endpoint is serving. When authentication is enabled, this endpoint may return `401 Unauthorized` with an auth challenge, which **does not mean the registry is dead**. Do not rely solely on container `running` status if the registry is not yet listening on the expected port.

### Step 5 — Pull a public image from Docker Hub

~~~bash
docker pull alpine:3.21
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' alpine:3.21
~~~

`alpine:3.21` is downloaded into the local image store for your platform; nothing has been sent to the lab registry yet.

### Step 6 — Tag for the private registry

~~~bash
docker image tag alpine:3.21 localhost:5055/course/alpine:3.21
docker image ls alpine
docker image ls localhost:5055/course/alpine
~~~

The new tag is only a **local reference** to the already downloaded image, not a second copy of its layers. `localhost:5055` is interpreted by Docker as the **registry host:port**; `course/alpine` is the repository path inside that registry.

### Step 7 — Push to the local registry

~~~bash
docker push localhost:5055/course/alpine:3.21
~~~

On success, the daemon sends the manifest and needed blobs to the registry. Identical layers can be deduplicated by content addressing; pushing does not necessarily upload every byte if the registry already holds the content.

**Note for Docker Engine/daemon:** When a non-TLS registry sits on the loopback of the same lab machine, Docker generally permits testing with `localhost`. If the daemon actually lives on another host/VM/remote context, the daemon's `localhost` will not point to where the registry listens, or HTTP registry policy may reject the connection. **Do not add an insecure registry to a production daemon configuration just to complete a lab.**

### Step 8 — Prove the registry stores the image independently of the local tag

Remove **only the newly added local tag** and pull again:

~~~bash
docker image rm localhost:5055/course/alpine:3.21
docker pull localhost:5055/course/alpine:3.21
docker image inspect --format 'TAGS={{json .RepoTags}} DIGESTS={{json .RepoDigests}}' localhost:5055/course/alpine:3.21
~~~

Because the local tag was removed while the registry retained the manifest/layers, pulling again proves the lab repository can serve the image. Some blobs may still remain in the image store from `alpine:3.21` and be reused; **there is no need to delete the original image** to prove the distribution path.

Run a quick container test:

~~~bash
docker run --rm localhost:5055/course/alpine:3.21 cat /etc/alpine-release
~~~

The output is normally the Alpine 3.21.x version matching the chosen image. This is a smoke test of an image **pulled from a private registry**, not proof a production application is ready.

### Step 9 — Clean up scoped lab resources

~~~bash
# Remove only the tag added by the lab; do not remove the original alpine:3.21 image.
docker image rm localhost:5055/course/alpine:3.21

# Stop and remove the registry container you created.
docker stop registry005-lab
docker rm registry005-lab
~~~

Volume `registry005-data` remains, preserving the registry contents for reuse. **If and only if you are sure this volume was created by the lab and the data is no longer needed**, remove it explicitly:

~~~bash
docker volume rm registry005-data
~~~

Removing the volume **deletes the lab registry's manifests/layer blobs** if there is no backup. Never run `docker system prune -a --volumes` to clean up an exercise, as its scope can affect other applications.

## 12. How does a local registry differ from a production registry?

| Component | Localhost lab registry | Production registry |
| --- | --- | --- |
| Transport | Local loopback HTTP for learning. | HTTPS/TLS with trusted CA or managed trust. |
| Authentication | None configured. | Token/OIDC integration, mTLS, basic auth over TLS, or appropriate mechanism. |
| Authorization | No team access controls in lab. | Pull/push/delete permissions per namespace/repository and role. |
| Storage | Single local Docker volume. | Durable storage, backup/restore, monitoring, and capacity policies. |
| Availability | Single test container. | HA/replication/load balancing as required by service SLAs. |
| Network | `127.0.0.1` only. | Segmented network, firewall, DNS, and controlled endpoints. |
| Lifecycle | Manual cleanup. | Retention, garbage collection, disaster recovery, and audit. |
| Supply chain | Tag/push/pull demo. | Digest pinning, source checks, scanning, signing, SBOM/provenance, promotion. |

**Never turn an unauthenticated HTTP example into a public deployment template.** If a registry must be accessed over a network, consult official CNCF Distribution documentation on TLS, authentication, and storage. For managed registries, use the provider's native features per organizational policy.

## 13. TLS and authentication in self-hosted registries

A private registry exposed over the Internet or an enterprise network requires at minimum:

1. **Clear DNS and endpoint**: e.g., `registry.example.org:5443`.
2. **Valid TLS and CA chain**: Docker daemons and clients must trust the certificate.
3. **Authentication**: identify users/CI/nodes permitted to interact.
4. **Authorization**: restrict pull/push/delete by repository and role.
5. **Credential protection**: rotation, secret managers, never writing tokens to images/logs.
6. **Auditing/monitoring**: auth failures, push/pull/delete activity, storage, and recoverability.

Example address:

~~~text
registry.example.org:5443/team/api:1.4.2
~~~

In `docker login`, `docker push`, and `docker pull`, do not add `https://` to the **image reference**. Docker Engine handles registry API connections according to the daemon's security configuration.

### Encountering self-signed certificates or an internal CA

The message:

~~~text
x509: certificate signed by unknown authority
~~~

is not evidence that the image tag is wrong. You must configure **CA trust** for the registry on the appropriate Docker Engine/client, while checking hostname/SAN, validity period, and certificate chain. Never disable TLS verification or mark a production registry as "insecure" just to suppress the error.

**Special note:** The Docker CLI and Docker daemon may reside on two different machines. Adding a CA on your laptop does not fix TLS trust on the daemon doing the pull/push.

## 14. Distinguishing a private registry from a registry mirror and cache

Three concepts often loosely called "internal registry" serve different functions:

| Model | Function | Behavior to check |
| --- | --- | --- |
| **Private registry repository** | Receives organization-pushed images and serves them for deployment. | Who has push/pull permissions, tag/digest, retention, signing. |
| **Registry pull-through mirror** | Proxies/caches content from an upstream registry per supported config. | Cache policy, freshness, upstream access permissions, rate limits. |
| **BuildKit cache registry reference** | Stores cache records to speed up builds. | `--cache-from`/`--cache-to`; not a release image. |

Example Buildx usage:

~~~bash
# CI TEMPLATE, requires a real registry and permissions.
docker buildx build \
  --cache-from type=registry,ref=registry.example.org/team/api:buildcache \
  --cache-to type=registry,ref=registry.example.org/team/api:buildcache,mode=max \
  --tag registry.example.org/team/api:1.4.2 \
  --push \
  .
~~~

`:buildcache` is for **reusing build steps**, while `:1.4.2` is for the **deployable image**. Do not configure Compose/Kubernetes to use a cache ref as an application image. Nor is a mirror a publisher verification mechanism: you still must control image sources and digests.

## 15. Releasing by tag or digest? The promotion question

An organization typically uses stages:

~~~mermaid
flowchart LR
    A["Reviewed commit"] --> B["Build + test + scan"]
    B --> C["Candidate image<br/>commit tag"]
    C --> D["Staging pulls exact digest"]
    D --> E{"Passed tests?"}
    E -->|"Yes"| F["Promote image/digest<br/>to production channel"]
    E -->|"No"| G["Reject and investigate"]
    F --> H["Production pulls exact digest"]
~~~

### Tags are convenient, but mutable

Tags like `dev`, `staging`, and `stable` can be continuously updated by publishers. Release tags like `1.4.2` should have control/immutability policies if supported by the registry, but **not every registry locks tags by default**.

### Digests are better for reproducibility

A controlled workflow typically includes:

1. CI builds/tests/scans the image and pushes to an authorized registry.
2. Record the digest returned by the registry alongside source commit/platform metadata.
3. Staging deploys **that exact image digest** and runs integration/smoke tests.
4. Upon approval, production pulls the same digest or a promoted copy with verified provenance.
5. Store release records for rollback, without relying on a mutable tag.

**Never pull only an AMD64 variant, retag it, push to another registry, and assume the entire multi-platform index is still intact.** For multi-platform promotion, use tools capable of copying full indexes/manifests or verified `buildx imagetools`/provider-native copies, then re-verify the platform list and digest on the destination registry.

### Compose example pinning a digest

~~~yaml
services:
  api:
    # Replace with a verified index/manifest digest from a real registry.
    image: registry.example.org/team/api@sha256:<actual-digest>
    restart: unless-stopped
~~~

This is an **illustrative config, not runnable without replacing the placeholder**. Compose also needs networks, ports, volumes, secrets, and healthchecks matching the real application. Digest pinning does not grant pull permissions: Docker Engine still requires appropriate registry credentials.

## 16. Supply chain security during image distribution

A registry is the **delivery point** in the software supply chain. It does not magically make a build secure.

| Risk | Control measure |
| --- | --- |
| Using impersonated images or wrong namespace | Allow only approved registries/namespaces; verify publishers and references. |
| Tag overwritten outside workflow | Restrict push rights, enable tag immutability when available, pin digests for deploy. |
| Registry credentials leaked in CI | Use least-privilege tokens, secret managers, rotation, and log masking. |
| Image contains CVEs/secrets | Scan per digest/platform; inspect Dockerfile, SBOM, and artifacts. |
| Registry spoofed via fake TLS endpoint | Correct DNS/TLS/CA, verify chain, never bypass certificate validation. |
| Build cache holds sensitive data | Never `COPY` secrets into images; use BuildKit secret/SSH mounts properly. |
| Image has right digest but untrusted source | Verify provenance, signatures/attestations, and release policy. |
| Multi-platform tag missing a variant | Inspect image index, each platform manifest, and smoke test on target nodes. |
| Image deleted when needed for rollback | Retention policies, backups, release pinning, and delete permission controls. |

A **private repository** restricts access but does not replace TLS encryption or content inspection. Conversely, a public image can be appropriate if the source is trusted, its digest is pinned, and other controls meet organizational standards.

## 17. Storage, retention, garbage collection, and availability

When operating a private registry, "deleting a tag" does not necessarily mean "immediately freeing blob storage." Registries store content by digest; many manifests can share references to the same layer blobs.

**Aspects to design:**

- **Capacity:** forecast image/tag counts, architectures, build velocity, and retention.
- **Retention:** keep enough images for rollbacks, incident investigation, and compliance.
- **Deletion:** manifest/tag deletion policies depend on registry product/config/API.
- **Garbage collection:** reclaim unreferenced blobs per vendor guidance; do not run carelessly while writers are active.
- **Backup/restore:** cover blob storage, metadata/config, credentials, and recovery procedures.
- **Replication/HA:** ensure registry workers/pods see consistent data; appropriate storage and load balancing.
- **Audit:** trace who pushed/deleted and which image digests were used in releases.

**Do not confuse local commands with registry deletion:** `docker image rm` removes references **in the Docker Engine's image store**, not manifests on Docker Hub or a private registry. Nor is `docker system prune` a retention tool for remote registries.

## 18. Push/pull troubleshooting table

| Symptom | Causes to check | How to resolve |
| --- | --- | --- |
| `denied: requested access to the resource is denied` | Wrong namespace/repository or token lacks push/pull permission. | Verify repository, login to right server, token scope, and organization permissions. |
| `unauthorized: authentication required` | Not logged in, expired token, or registry requires auth. | Check `docker login` and credential helper; distinguish auth from TLS connection. |
| `manifest unknown`, `not found` | Tag/digest does not exist in registry/repository. | Verify full name, tag, digest, and retention policies. |
| `no matching manifest for linux/arm64` | Registry lacks an ARM64 variant. | `docker buildx imagetools inspect`, build/push the right platform. |
| `x509: certificate signed by unknown authority` | Docker Engine does not trust CA or cert chain is wrong. | Fix CA trust/TLS, hostname/SAN, and cert; do not disable TLS casually. |
| `server gave HTTP response to HTTPS client` | Registry endpoint is HTTP while client expects HTTPS, or misconfigured proxy. | Lab is loopback-only; production deploys proper TLS. |
| `connection refused` / `timeout` | Registry not listening, wrong port, firewall/DNS/proxy/network. | `docker ps`/logs on registry host, TCP/TLS connectivity, correct context. |
| `429 Too Many Requests` | Pull rate limit or abuse throttling (especially Hub). | Authenticate properly, monitor usage, use authorized cache/mirror, tune pipelines. |
| Push succeeded, yet deploy still runs old version | Existing containers weren't recreated; tag may point to new content. | Compare image ID/digest, pull and recreate per workflow, not just restart. |
| `docker image ls` shows tag, registry lacks it | Only built/tagged locally, not pushed yet. | `docker push` and verify manifest in registry. |
| `docker push` fails even though `docker build` succeeded | Build and registry push are two separate phases. | Check auth/TLS/network/quota; do not declare release successful. |
| Registry has tag, remote machine cannot pull | Credentials/network/TLS on **that node** differ from publishing machine. | Check the exact Docker Engine, context, IAM, and firewall to registry. |
| Pulled multi-platform image, running gives `exec format error` | Binary mismatches CPU/ABI or unsupported runtime. | Check platform and binary, not just image tag; test on target node. |
| Registry disk full despite removing tags | Blobs still referenced or garbage collection needed. | Use product retention/GC and verify rollback capability before pruning. |
| Lab registry on `localhost` unreachable from remote Docker context | Daemon's `localhost` differs from laptop. | Use local lab; production uses authorized TLS/DNS endpoints. |

### Evidence-based investigation order

1. **Is the image name exact?** Verify registry host/port, namespace, repository, and tag/digest.
2. **Right Docker Engine?** `docker context show`, `docker info`, check CI builder.
3. **Is the registry serving?** Check DNS, TLS, `/v2/` endpoint, and server logs.
4. **Are permissions right?** Registry credentials, token scope, RBAC, and repository visibility.
5. **Was the image actually pushed?** `docker buildx imagetools inspect` or registry API.
6. **Is the platform right?** Check manifest/index, binary, test running on target node.
7. **Did the node deploy the exact digest?** Pull on node, inspect container, smoke test/logs.

Do not start by granting registry-wide admin rights or disabling TLS unless proven to be the cause.

## 19. Case study: CI reports green build, staging still fails to pull

A team uses Docker Hub for base images and a private registry `registry.example.org` for backend images. CI reports "Build succeeded", yet staging deployment logs:

~~~text
manifest unknown
~~~

**Observations:**

1. CI successfully built local image `api:ci-482`.
2. The pipeline tagged `registry.example.org/team/api:1.4.2`, but no confirmed push step ran.
3. Staging pulled the exact `registry.example.org/team/api:1.4.2` and the registry returned `manifest unknown`.
4. An operator ran `docker image ls` on the CI runner, saw the image, and assumed it was published.

**Analysis:** `docker image tag` only creates a local name. The registry had no manifest/tag because `docker push` failed or was not executed. The proper fix is adding a push step in an authorized release job, verifying the digest/manifest at the registry after push, and only then allowing staging to deploy.

**Improved workflow:**

~~~text
Source commit
  -> Build + unit/integration tests
  -> Scan / check SBOM, policy, and source
  -> Apply release tag or commit tag
  -> Push to registry (fail pipeline on error)
  -> Verify digest/platform from registry
  -> Staging pulls exact digest + smoke test
  -> Production approval
  -> Production pulls exact digest + observe runtime
~~~

If the registry has the right tag yet staging still fails, the next step is not rebuilding immediately: distinguish `401/403`, TLS, DNS/port, `429`, and platform. The error name and timeline pinpoint which layer to fix.

## 20. Self-check questions

**Q1.** After `docker build -t team/api:1.0 .`, does the image automatically appear in the Docker Hub repository?

*Hint:* No. Building creates the image in the builder output/image store; an authorized push and registry verification are required.

**Q2.** Why does `docker image tag api:ci myorg/api:1.0` not put the image on Hub?

*Hint:* Tagging only creates another local reference. `docker push myorg/api:1.0` actually transfers content/manifests to the registry.

**Q3.** `docker push` completed on the CI runner. Does that mean production is running the new image?

*Hint:* Not yet. Production must pull the exact reference/digest, create or recreate containers, and pass healthchecks.

**Q4.** A multi-platform image tag has two manifests for AMD64/ARM64. Do two hosts pulling the same tag necessarily receive the same binary?

*Hint:* No. Each platform typically has its own binaries/config/layers via the image index.

**Q5.** You see `429 Too Many Requests` when pulling from Docker Hub. Should you conclude the image does not exist?

*Hint:* No. Check usage limits/throttling and account policies; do not confuse with `manifest unknown`.

**Q6.** Is `docker login registry.example.org/team/api` a valid server address?

*Hint:* No. Log in using the registry's hostname/port without the repository path.

**Q7.** Why can an HTTP-only registry on `127.0.0.1` be suitable for a lab yet unsuitable for production?

*Hint:* Labs are confined to loopback; production needs TLS, authentication, authorization, network controls, backups, and monitoring.

**Q8.** Does deleting a local image with `docker image rm` delete the manifest in a private registry?

*Hint:* No. The daemon's image store is separate from the registry server; registry deletion/retention is a distinct process.

**Q9.** Digests identify content. Does digest pinning prove an image has no security vulnerabilities?

*Hint:* No. You still need source authentication, vulnerability scanning, signatures/provenance, and patch management.

**Q10.** Why should a production pull token not have push and repository delete permissions?

*Hint:* Principle of least privilege: workloads only need to read images to start, not alter or delete released artifacts.

## 21. Checklist for implementing an image distribution flow

- [ ] Identify which registry is used for base images, internal build images, and production images.
- [ ] Repository names include full registry host/port/namespace; do not confuse Docker Hub with private registries.
- [ ] Repository creation, public/private visibility, and IAM/RBAC are configured properly.
- [ ] CI uses least-privilege tokens/service identities; never hardcode passwords or tokens.
- [ ] Images are tested, scanned, and verified per policy before pushing.
- [ ] Push is an explicit pipeline step, and push failure fails the release.
- [ ] After push, image digest and platform manifests are verified **at the registry**.
- [ ] Deployments use tags/digests with reproducibility, rollback, and immutability controls.
- [ ] Docker Engine on each node has proper TLS trust, DNS/network, and pull permissions.
- [ ] Production registry has TLS, authorization, backups, retention, monitoring, and recovery capability.
- [ ] Builder cache/mirrors are kept distinct from release image repositories.
- [ ] Verify containers actually run the intended image digest and the application is healthy.

## 22. Summary

In Docker, **the registry is the distribution link** between where images are built and where applications run. Docker Hub offers image sharing at scale; private registries let organizations control storage location, access permissions, and release workflows per their needs. Regardless of model, the right process remains **build → test → tag → log in/authorize → push → verify digest and platform → pull → deploy → check runtime**.

Never equate **local images with pushed images**, **tags with digests**, **private repositories with secure images**, or **build caches with release images**. By deliberately maintaining these boundaries and using TLS, IAM, digest pinning, scanning, and monitoring, teams can run Dockerfile/BuildKit/Compose pipelines more reliably and audit the origin of running containers.

## Official references

- [Docker Docs — Docker Hub repositories](https://docs.docker.com/docker-hub/repos/): managing namespaces, repositories, and access permissions.
- [Docker Docs — Create a Docker Hub repository](https://docs.docker.com/docker-hub/repos/create/): creating public/private repositories.
- [Docker Docs — Docker Hub pull usage and limits](https://docs.docker.com/docker-hub/usage/pulls/): pull rate rules and distinguishing errors.
- [Docker Docs — docker login](https://docs.docker.com/reference/cli/docker/login/): authentication, credential helpers, and `--password-stdin`.
- [Docker Docs — docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): setting local references and specifying registries.
- [Docker Docs — docker image push](https://docs.docker.com/reference/cli/docker/image/push/): uploading images to a registry.
- [Docker Docs — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): fetching images from a registry, tags/digests, and platforms.
- [Docker Docs — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspecting image indexes/manifests at the registry.
- [CNCF Distribution — Deploy a registry server](https://distribution.github.io/distribution/about/deploying/): local registries, TLS, authentication, and storage.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): API model and distributing OCI artifacts.
