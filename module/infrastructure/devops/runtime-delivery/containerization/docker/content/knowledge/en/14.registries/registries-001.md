# Registry, repository, and tag in a full image name

When you type `docker pull nginx:latest` or `docker run ghcr.io/team/service:1.4.0`, Docker needs to know **where to get the image**, **which group/storage it belongs to**, and **which version to select**. That information lives in the *image reference*. Misunderstanding a colon, a path segment, or a default tag can cause Docker to pull the wrong image, fail to find the repository, or push an artifact to an unintended registry.

This lesson belongs to the **Registry** chapter of the Docker module. The content builds on Docker Engine, images/layers, Dockerfile, BuildKit/Buildx, and Compose: from an image built locally to how images are named, stored, pulled, distributed, and traced in a CI/CD workflow.

**Key takeaway:** `registry` identifies the image storage service; `repository` identifies the collection of images under a path in the registry; `tag` is a **mutable reference label** pointing to a manifest/image; and `digest` is a content-based identifier that pins the exact referenced object.

> **Scope:** The examples below use Docker CLI on Linux, macOS, or Docker Desktop. Addresses such as `registry.example.com`, `registry.internal.example`, and certain account names are **illustrative**, not live registries available for test logins or pushes. The initial labs work only with local images; push commands require your permissions on the corresponding registry.

## 1. Structure of a full image name

Example:

```text
registry.example.com:5000/team/payments-api:2.4.1
└───────── registry ─────────┘ └── repository ──┘ └tag┘

Registry : registry.example.com:5000
Namespace: team
Repository name/path: team/payments-api
Tag      : 2.4.1
```

As a learning convention, we can split this into **registry host**, **namespace**, **repository name**, and **tag**. In Docker syntax, **the namespace is part of the repository path**: the entire `team/payments-api` is the repository name relative to the registry, where `team` typically represents the user, organization, or owning group.

A general representation:

```text
[REGISTRY_HOST[:PORT]/]REPOSITORY_PATH[:TAG]

Or referencing by digest:

[REGISTRY_HOST[:PORT]/]REPOSITORY_PATH@sha256:<digest-64-hex>
```

Do not put `https://` in an image reference when typing `docker pull` or `FROM` in a Dockerfile. Docker uses the registry protocol over HTTPS according to connection configuration, but **an image name is not an HTTP URL**.

| Component | Example | Role |
| --- | --- | --- |
| Registry | `registry.example.com:5000` | DNS name/IP and port of the registry service |
| Repository path | `team/payments-api` | Path of the image repository inside the registry |
| Namespace | `team` | First segment of the repository path, usually indicating the owner |
| Tag | `2.4.1`, `stable`, `latest` | Label selecting an attached manifest in the repository |
| Digest | `sha256:...` | Content identifier of a specific manifest or image index |

A registry can allow multiple path segments, such as `registry.example.com/platform/backend/payments-api:2.4.1`. Rules for namespaces, hierarchy depth, and access permissions may differ across Docker Hub, GHCR, and private registries; do not assume every registry organizes repositories at exactly one level.

### 1.1. Relationship diagram

```mermaid
flowchart TD
    R["Registry<br/>registry.example.com"] --> A["Repository<br/>team/payments-api"]
    R --> B["Repository<br/>team/orders-api"]
    A --> T1["Tag 2.4.1"]
    A --> T2["Tag stable"]
    A --> T3["Tag latest"]
    T1 --> M["Manifest or image index"]
    T2 --> M
    T3 --> N["Another manifest or image index"]
    M --> L["Corresponding config, layers, and platform"]
    N --> K["Different config, layers, and platform"]
```

The diagram shows that multiple tags **can** point to the same object; a tag can also be updated to point to another object over time. A tag is not equivalent to a new physical copy of all layers.

## 2. Docker Hub and hidden defaults

When you omit a registry, Docker normally assumes **Docker Hub**, with the canonical registry name `docker.io`. For official images with only a single name, Docker uses the default namespace `library`. When no tag or digest is specified, Docker defaults to the `latest` tag.

| What you write | Name interpreted under default conventions |
| --- | --- |
| `alpine` | `docker.io/library/alpine:latest` |
| `alpine:3.22` | `docker.io/library/alpine:3.22` |
| `nginx:stable` | `docker.io/library/nginx:stable` |
| `myuser/myapp` | `docker.io/myuser/myapp:latest` |
| `myorg/api:1.0.0` | `docker.io/myorg/api:1.0.0` |
| `ghcr.io/myorg/api:1.0.0` | Registry is `ghcr.io`, not Docker Hub |
| `localhost:5000/demo/api:dev` | Specified registry is `localhost:5000` |

**Important:** `library` is the namespace reserved for Docker Official Images on Docker Hub; a regular user cannot arbitrarily push their own images under `docker.io/library/...`. For custom-built images shared via Docker Hub, the namespace normally needs to be an account or organization name to which you have push permissions.

### 2.1. latest is a tag name, not a promise

`latest` is **not automatically determined by Docker** to be the newest version by creation date, highest application version, or most stable build. It is a **specific tag name** that the repository maintainer decides which manifest to attach to.

The following two operations have different meanings:

```bash
docker pull alpine
docker pull alpine:3.22
```

The first command uses `alpine:latest` by default. The second command requests tag `3.22`. The actual content of each tag depends on the registry at pull time. A repository may **not have a `latest` tag**; in that case, omitting the tag does not automatically select another tag.

Because a tag can move to new content, using `FROM alpine:3.22` still does not guarantee that a build today and a build months later receive the exact same manifest. When strict reproducibility is required, teams can **pin the digest** and manage a version/security update process.

### 2.2. Identifying the registry host

In Docker's image reference parsing, the first component before `/` is usually treated as a registry host when it contains a dot `.`, a colon `:`, or is `localhost`. For example:

```text
example.com/team/app:1.0        # example.com is the registry host
registry.internal:5000/app:v1   # registry.internal:5000 is the registry host
localhost/team/app:v1          # localhost is the registry host
team/app:v1                    # Docker Hub, namespace is team
```

This is why you should not use `registry/app:1.0` and assume `registry` refers to a server on your LAN: without a dot/port or `localhost`, Docker may interpret `registry` as a namespace on Docker Hub. To use a private registry, write a clearly distinguishable hostname, such as `registry.internal.example/team/app:1.0` or `registry:5000/team/app:1.0`.

## 3. How does a repository differ from an image, a tag, and a Git repository?

A **registry** is a service that stores and distributes image artifacts via an API; a registry can run internally, in the cloud, or be provider-managed. A **repository** is a path within a registry where related tags and manifests are organized. A **tag** is a named reference, not a directory containing source code.

| Term | Example | Question it answers |
| --- | --- | --- |
| Registry | `ghcr.io` | Which service stores the image? |
| Image repository | `acme/payments-api` | Which application/artifact collection does it belong to? |
| Tag | `1.4.0` | Which version label or release channel? |
| Manifest | OCI/Docker image manifest | Which config/layers form an image for one platform? |
| Image index | OCI index/manifest list | Which manifests correspond to different platforms? |
| Git repository | `git.example.com/team/payments-api.git` | Where do the source code and commit history live? |

A Git repository holds **source code and change history**. An image repository in a registry holds **image manifests/layers** and tags. These two systems may use very similar paths, but they are not the same object; a build from one Git commit can be pushed to multiple different registries/repositories, with tags assigned by the pipeline.

### 3.1. A repository can have multiple tags

Example in the same repository `ghcr.io/acme/payments-api`:

```text
ghcr.io/acme/payments-api:1.4.0
ghcr.io/acme/payments-api:1.4
ghcr.io/acme/payments-api:stable
ghcr.io/acme/payments-api:build-20261130
```

These are **different references**, not a claim that they always contain different bytes. Conversely, the `stable` tag can be repointed to a new release. A repository can also hold multiple images for different platforms via a manifest index.

### 3.2. Tagging policy

| Tag type | Example | Benefit | Things to note |
| --- | --- | --- | --- |
| Semantic version | `1.4.2` | Easy communication about release versions | Tags can still be overwritten if the registry does not prevent it |
| Commit identifier | `git-a1b2c3d` | Links back to source revision | Must verify the build actually came from that commit |
| Build ID | `build-1042` | Easy pipeline traceability | Build ID needs to be unique within the organization's scope |
| Channel | `dev`, `staging`, `stable` | Represents release streams | Usually a **moving tag** |
| Default | `latest` | Short, convenient for quick tests | Does not prove newest or stable |

In release environments, record both a **human-readable tag** and the **actual digest after push**. When a deployment must reproduce the exact same image, pin the digest instead of relying solely on tag immutability.

## 4. Tag is not image ID or digest

Docker manages several types of identifiers for different purposes:

| Reference type | Form | Property |
| --- | --- | --- |
| Name + tag | `ghcr.io/acme/api:1.4.0` | Human-readable; tag can be updated |
| Name + digest | `ghcr.io/acme/api@sha256:<64-hex>` | Pins a manifest/index object by content |
| Local Image ID | `sha256:<64-hex>` in `docker image inspect` | Identifies the image config in the Engine's image store |
| Layer digest | `sha256:...` | Identifies a layer blob/data; does not replace manifest digest |

**Important distinction:** The digest displayed after `docker pull` or `docker push` is usually the digest of the **manifest or image index on the registry**. The local Image ID is usually based on the **image configuration**. Both may start with `sha256:`, but they **do not have to match** and cannot be used interchangeably.

### 4.1. Pulling by digest

When you need the exact approved artifact, obtain a **real** digest from the registry, `docker push` output history, `docker pull` output, or an appropriate inspection tool; then use:

```bash
# Replace DIGEST_SHA256 with the actual verified 64 hex digits.
docker pull ghcr.io/acme/api@sha256:DIGEST_SHA256
```

The illustrative command above **cannot be run verbatim** because `DIGEST_SHA256` is a placeholder and `ghcr.io/acme/api` is only an example repository. A valid pinned reference has the form `repository@sha256:` followed by a real hex checksum.

A Dockerfile can also reference a base image by digest:

```dockerfile
# Illustrative syntax: replace the checksum with a valid digest from the registry.
FROM alpine@sha256:DIGEST_SHA256
```

Digest pinning helps avoid content changes caused by moving tags. However, **it does not by itself guarantee an image is secure**, and it also means you **do not automatically receive new patches**; you need a mechanism to detect updates, verify provenance and vulnerabilities, and intentionally bump the digest.

### 4.2. Multi-architecture images: one tag, multiple executables

Many modern images are **multi-platform images**: the same tag can point to an **image index** (Docker manifest list) containing separate manifests for `linux/amd64`, `linux/arm64`, and other platforms.

```mermaid
flowchart TD
    TAG["Repository:tag<br/>acme/api:1.4.0"] --> IDX["Image index<br/>digest sha256:..."]
    IDX --> AMD["Manifest linux/amd64<br/>digest sha256:..."]
    IDX --> ARM["Manifest linux/arm64<br/>digest sha256:..."]
    AMD --> L1["amd64 layers + config"]
    ARM --> L2["arm64 layers + config"]
```

Therefore, two machines both pulling `alpine:3.22` can receive **different binaries/layers matching their architecture**, even with the same tag reference. When using the index digest, the registry selects the manifest corresponding to the platform; when using a digest of a single-platform manifest, ensure that platform matches the host or has compatible execution support.

Inspect a real reference on a registry:

```bash
docker buildx imagetools inspect alpine:3.22
docker pull --platform linux/amd64 alpine:3.22
```

`imagetools inspect` reads metadata on the registry and should not be mistaken for downloading the full image like `pull`. `--platform` selects the desired variant when the repository supports it; choosing an architecture different from the host machine does not automatically guarantee the binary can run without appropriate emulation/virtualization.

## 5. From docker build to docker tag, docker push, and docker pull

Typical release flow:

```mermaid
flowchart LR
    SRC["Source + Dockerfile"] --> B["docker build / buildx"]
    B --> L["Image in local builder/Engine"]
    L --> T["docker tag<br/>set target reference"]
    T --> P["docker push<br/>upload manifest/layers to registry"]
    P --> R["Registry<br/>repository:tag"]
    R --> Q["docker pull<br/>download to another Engine"]
    Q --> RUN["docker run / Compose"]
```

**These steps are independent:** `docker tag` only attaches **another reference name to an image already present locally**, without uploading layers or rebuilding; `docker push` actually sends the needed content to the registry; `docker pull` downloads the image from the registry to an environment with access permissions.

### 5.1. Attaching a new tag to a local image

Safe hands-on example using a common public image:

```bash
# May require internet access if the image is not already cached locally.
docker pull busybox:1.36

# Assign two different names to the same local image.
docker tag busybox:1.36 local-lab/busybox-demo:0.1.0
docker tag busybox:1.36 local-lab/busybox-demo:dev

# Observe name, tag, and image ID.
docker image ls local-lab/busybox-demo
docker image inspect --format '{{.Id}}' local-lab/busybox-demo:0.1.0
docker image inspect --format '{{.Id}}' local-lab/busybox-demo:dev
```

In this experiment, both new tags have the **same image ID** because they point to the same newly tagged image. Docker does not create two full physical copies of the image just because `docker tag` was called twice.

Here, `local-lab/busybox-demo` **still follows the default Docker Hub repository syntax**, even though you only created the tag locally. The name `local-lab` does not specify a registry running on localhost. **Do not run `docker push`** on these tags unless you have permissions and intend to publish them to Docker Hub.

Inspect metadata:

```bash
docker image inspect --format '{{json .RepoTags}}' local-lab/busybox-demo:0.1.0
docker image inspect --format '{{json .RepoDigests}}' local-lab/busybox-demo:0.1.0
docker image ls --digests local-lab/busybox-demo
```

`RepoTags` shows the associated local names/tags, while `RepoDigests` and the `DIGEST` column may be empty or `<none>` for an image only built/tagged locally without registry digest metadata. Do not fabricate a manifest digest by taking `.Id` and prepending `repo@sha256:...`.

### 5.2. Naming for another registry

Creating a **local reference** for a private registry does not require connecting to that registry immediately:

```bash
docker tag local-lab/busybox-demo:0.1.0 \
  registry.internal.example:5000/lab/busybox-demo:0.1.0

docker image ls registry.internal.example:5000/lab/busybox-demo
```

The command above only adds a local name. It **does not prove** that `registry.internal.example:5000` exists, that you are logged in, that you have push permissions, or that it supports appropriate HTTP/TLS.

### 5.3. Pushing to a registry under your management

An **illustrative** command sequence requiring a real registry, DNS/network, TLS, repository permissions, and valid credentials:

```bash
# Log in to your organization's registry; do not record passwords in command history.
docker login registry.internal.example:5000

# Release an image that has been tested, tagged, and targeted properly.
docker push registry.internal.example:5000/lab/busybox-demo:0.1.0
```

**Do not perform the push part in the lab if you do not own that registry.** The name `registry.internal.example` is only a placeholder. In real work, verify the exact organization/registry/repository/visibility and upload policy; a wrong push command can publish an artifact outside the intended scope.

If using a CI token to log in, instead of passing a password on the command line, you can use:

```bash
# REGISTRY_TOKEN/REGISTRY_USER must be supplied by CI via a secure secret mechanism.
printf '%s' "$REGISTRY_TOKEN" | \
  docker login registry.internal.example:5000 \
    --username "$REGISTRY_USER" --password-stdin
```

Docker supports credential store/helper mechanisms. Check permissions and credential storage locations in your CI environment; avoid printing tokens to logs, committing Docker's `config.json`, or letting jobs from untrusted sources use push permissions.

### 5.4. Pulling and running in another environment

A machine with access to the registry can run:

```bash
docker pull registry.internal.example:5000/lab/busybox-demo:0.1.0
docker run --rm registry.internal.example:5000/lab/busybox-demo:0.1.0 echo ok
```

This is an illustrative command based on an existing tag. For real application images, CI/CD should record the digest after push, test the published image, and use the exact same artifact when promoting from staging to production instead of rebuilding from source in every environment.

### 5.5. Buildx and where images are exported

With Docker Buildx, a build command does not necessarily load the result into the **local Docker Engine image store**. The export behavior depends on the driver and output:

```bash
# Build single-platform and load the result into the local image store if the builder supports it.
docker buildx build --platform linux/amd64 \
  --load -t local-lab/app:1.0.0 .

# Build and push directly to an authorized registry, commonly used in CI.
docker buildx build --platform linux/amd64,linux/arm64 \
  --push -t registry.internal.example:5000/team/app:1.0.0 .
```

Both commands require a **real Dockerfile and build context**; the second also requires a multi-platform build, a builder capable of building the target platforms, and write access to the target registry. **Do not run `--push`** against the illustrative registry above.

When using `--push`, Buildx exports the image directly to the registry; it does not need a separate `docker tag` command if the target reference is already specified in `-t`. This is why the image name matters right from build time.

## 6. Registries and repositories have permission and security boundaries

**A repository name is not an access control.** A path like `mycompany/payments-api` does not guarantee that only company employees can pull the image; access depends on registry configuration, namespace, repository visibility, and authentication policies.

| Topic | What to check |
| --- | --- |
| Public/private repository | Who can view manifests and download layers? |
| Pull permission | Does runtime/CI require a read-only token or login? |
| Push permission | Are only release pipelines allowed to write tags and manifests? |
| TLS/registry trust | Are the hostname and certificate trusted? Is valid HTTPS used? |
| Tag overwrite | Does the registry allow overwriting or deleting released tags? |
| Retention | Under what policy are old tags, manifests, and blobs kept/deleted? |
| Scanner/signature/SBOM | Is the artifact scanned, provenance-verified, and compliant with deployment policy? |
| Multi-platform support | Does the registry/index support the required OS/architectures? |

Docker uses HTTPS by default for standard registries; for a self-signed CA registry, install trust for the appropriate Docker daemon/builder or use an organization-approved TLS solution. Do not casually configure `insecure-registries` or disable TLS verification just to make a push command pass, as that can expose credentials or open traffic to tampering.

**Docker context/daemon:** When working with a remote Docker Engine, registry paths are resolved and connected by the daemon/builder. `localhost:5000` does not always point to your CLI machine; it may be the loopback of the Engine/VM/builder machine. Verify the network path before testing a private registry on localhost.

## 7. Where are image references used?

The same naming convention appears in multiple places in Docker:

### In a Dockerfile

```dockerfile
# Base image from Docker Hub, with an explicit tag.
FROM python:3.13-slim

WORKDIR /app
COPY . .
CMD ["python", "app.py"]
```

`FROM python:3.13-slim` corresponds to repository reference `docker.io/library/python` with tag `3.13-slim`; it does not mean the Python interpreter is downloaded directly from GitHub. For production, consider pinning the digest and managing periodic updates.

### In docker run

```bash
docker run --rm busybox:1.36 echo hello
```

Docker Engine creates a container from a matching local image, or may pull according to policy/settings if absent. `docker run` does not check the registry by default on every run to see if a local tag has changed; if you need the latest for a tag, use `docker pull` or an appropriate pull policy before creating a new container.

### In Docker Compose

```yaml
services:
  api:
    image: ghcr.io/acme/payments-api:1.4.0
    restart: unless-stopped
```

Compose uses this reference to know which image to pull/run according to the pull policy and deployment configuration. The `image:` field does not grant registry permissions; the deployment environment still needs appropriate credentials if the repository is private.

### In CI/CD

```text
Git commit / CI job
    → docker buildx build -t REGISTRY/REPO:VERSION --push
    → record the digest returned by the registry
    → verify/attest the artifact
    → deploy REGISTRY/REPO@sha256:<verified-digest>
```

Do not confuse **image version** with **application release**: a build from the same source can produce a different digest if the base, dependencies, or build environment differ. Tags should be accompanied by appropriate provenance metadata so the team knows *which image is actually deployed*.

## 8. Common mistakes when reading and writing image names

| Command or action | Problem | How to understand/fix |
| --- | --- | --- |
| `docker pull app` | Defaults to Docker Hub and `latest`; may not be your private image | Specify the registry, namespace, repository, and tag from an approved source |
| `docker pull team/app:1.0` | `team` may be a Docker Hub namespace, not an internal network host | Write the full registry hostname, e.g. `registry.example.com/team/app:1.0` |
| `docker pull https://registry.example.com/team/app:1.0` | Confusing URL and image reference | Remove `https://` from the image name |
| `registry.example.com:5000/team/app:1.0` | Two colons serving two roles | `:5000` is the registry port; `:1.0` is the tag |
| `docker tag app:1.0 repo:prod` then assuming it is deployed | Local tagging does not upload or restart containers | Push the image, pin the digest, and deploy via the proper pipeline |
| `latest` is always the newest | The tag may not exist or may point to any build | Choose a tag with a clear release policy and pin digest when needed |
| `myteam/app:stable` | Sounds stable, but the tag can be moved | Record the approved digest and overwrite policy |
| Empty `RepoDigests` for a local image | No applicable registry digest metadata | Do not use local image ID in place of manifest digest |
| Pinned `repo@sha256:...` | Guarantees manifest/index content, **does not guarantee security** | Check source, signatures, scans, and update periodically |
| Correct tag pulled, fails with `exec format error` | Wrong OS/CPU architecture or incompatible binary in image | Inspect platform, image index, `--platform`, rebuild for the right architecture |

## 9. Troubleshooting pull, push, and reference errors

| Error/symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `invalid reference format` | Syntax error in name: URL scheme included, invalid characters/structure | Check exact `registry/repository:tag` syntax, remove `https://` |
| `repository name must be lowercase` | Image repository path contains uppercase letters | Use lowercase repository paths; tags can use allowed characters |
| `manifest unknown` / `not found` | Repository/tag/digest does not exist or has not been pushed | Check registry, namespace, tag, digest, and visibility policy |
| `pull access denied` / `repository does not exist` | Wrong name or missing read permission | Confirm full name, `docker login` to the right registry, and repository ACL |
| `unauthorized: authentication required` | Missing/expired credentials | Use valid credentials/token with least privilege |
| `denied: requested access to the resource is denied` on push | Account/token lacks write permission, wrong namespace | Verify owner/namespace and pipeline push permissions |
| `x509: certificate signed by unknown authority` | Docker daemon/builder does not trust the registry's CA | Configure CA trust properly; do not disable TLS casually |
| `no such host` | Incorrect registry host DNS or DNS fails to resolve in Engine environment | Check hostname/context, DNS, VPN/network policy |
| `connection refused` | Registry/port not running or wrong route/firewall | Check port, HTTPS/TLS, firewall, proxy, daemon location |
| `no matching manifest for linux/arm64` | Tag has no variant for the requested platform | Check `imagetools inspect` and build/publish the appropriate platform |
| `toomanyrequests` / HTTP 429 | Hit registry pull/rate limit | Check provider policy, auth/cache mechanisms, and controlled retries |
| Image shows in `docker image ls` but pull says not found | Local tag not pushed yet or different target registry | Distinguish local image store from remote registry, verify image reference |

### 9.1. Short investigation workflow

1. **Read the exact reference:** Is there a registry host, or is it defaulting to `docker.io`? Are namespace, repository, and tag/digest all present?
2. **Check local state:** `docker image ls`, `docker image inspect`, `docker context show` to avoid targeting the wrong Docker daemon.
3. **Separate network from permission errors:** DNS, TLS/certificate, registry connectivity, pull/push tokens, repository visibility.
4. **Check manifest and platform:** Does the tag exist? Does `docker buildx imagetools inspect REFERENCE` list the needed platforms?
5. **Check tag and digest:** Was the tag overwritten? Is the deployment using the exact released digest?
6. **Protect logs:** Do not paste credentials, auth headers/tokens, confidential registry output, or full Docker configs into public channels for debugging.

## 10. Lab: testing local tags without push permissions

Perform this on a Docker Engine used for learning. The only requirement is having `busybox:1.36` (or permission to pull it from Docker Hub):

```bash
# 1. Pull the image and add two local-only tags
docker pull busybox:1.36
docker tag busybox:1.36 local-lab/hello:1.0
docker tag busybox:1.36 local-lab/hello:stable

# 2. See multiple names referencing the same image ID
docker image ls local-lab/hello
docker image inspect --format '{{.Id}}' local-lab/hello:1.0
docker image inspect --format '{{.Id}}' local-lab/hello:stable

# 3. Run the same command using each tag
docker run --rm local-lab/hello:1.0 echo version-1
docker run --rm local-lab/hello:stable echo stable

# 4. Create a reference solely to observe registry:port syntax
docker tag local-lab/hello:1.0 localhost:5000/lab/hello:1.0
docker image ls localhost:5000/lab/hello
```

**Observation:** All three newly created local references can point to the same image ID. The reference `localhost:5000/lab/hello:1.0` has not been pushed to any registry running on port 5000; it is only a local tag and does not create a registry server.

**Clean up only the tags created in this lab** (do not delete the shared `busybox:1.36`):

```bash
docker image rm local-lab/hello:1.0 local-lab/hello:stable \
  localhost:5000/lab/hello:1.0
```

Removing a tag may fail if a container still references it or another agent uses the image; clean up only the objects you created. You do not need to run `docker image prune -a` or `docker system prune` to complete this lesson.

### 10.1. Advanced exercise (only if you have your own test registry)

If you already have a private registry where you are **authorized to push**, do the following:

1. Choose a namespace/repository dedicated to the lab, not a production application name.
2. Tag `busybox:1.36` as `REGISTRY_HOST:PORT/NAMESPACE/REPOSITORY:VERSION`, replacing all parts with real values.
3. Log in securely with credentials having only the required permissions, and push a test tag.
4. Observe the digest recorded after push; compare it with the local image ID to explain why the two values are not the same kind of identifier.
5. From another authorized Docker Engine, pull by tag and then by the obtained digest. Verify it runs on the right platform.
6. Delete the test tag according to registry policy when finished and revoke temporary tokens if any.

## 11. Self-check questions

1. Break down `registry.company.example:5443/platform/order-service:2026.11.30`: what are the registry host, port, repository path, namespace, and tag?
2. Which reference does `alpine` correspond to when Docker applies defaults? What is the role of the `library` namespace?
3. Why does `team/app:1.0` not necessarily refer to an internal registry with hostname `team`?
4. Does `docker tag` upload the image or duplicate all layers? Which command actually sends an image to a registry?
5. Why does `latest` not guarantee the running application is the newest or a stable build?
6. A repository contains tags `1.4.0`, `stable`, and `latest`. Do these three tags necessarily represent three different images?
7. When should you use `repository@sha256:...` instead of `repository:tag`? In return, what security update activity must be maintained?
8. Local image ID, manifest digest, and layer digest all start with `sha256:`; why cannot they be swapped arbitrarily?
9. Why might a tag work on `linux/amd64` yet fail with `no matching manifest` on `linux/arm64`?
10. An image appears in `docker image ls`, yet operations on another machine cannot pull it. List possible causes regarding naming, push, authentication, and registry network.
11. Why do repository and tag names not by themselves guarantee access control or trustworthiness of an image?
12. When deploying, how does saving the digest after push help trace incidents and roll back more accurately?

## References

- [Docker CLI — docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): structure of registry, namespace, repository, tag, and Docker Hub defaults.
- [Docker CLI — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): pulling by tag/digest, pulling from other registries, platform selection.
- [Docker CLI — docker image push](https://docs.docker.com/reference/cli/docker/image/push/): uploading images and tags to a registry.
- [Docker CLI — docker image ls](https://docs.docker.com/reference/cli/docker/image/ls/): local images, tag column, image ID, and digest.
- [Docker CLI — docker login](https://docs.docker.com/reference/cli/docker/login/): managing login and credentials.
- [Docker Docs — Share your image on Docker Hub](https://docs.docker.com/learn/content/share-your-image-on-docker-hub/): how to read registry, namespace, repository, and tag in a full name.
- [Docker Docs — Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/): digests of manifests and multi-platform image indexes.
- [Docker CLI — docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): viewing manifests and platform lists on a registry.
- [Docker Docs — OCI image and distribution](https://docs.docker.com/get-started/docker-concepts/the-basics/what-is-a-registry/): role of a registry in storing and distributing container images.
