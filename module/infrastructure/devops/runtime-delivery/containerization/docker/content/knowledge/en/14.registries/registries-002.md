# Renaming with docker tag before pushing an image

## 1. Why rename an image before pushing?

When building a Docker image on a development machine, we often assign a simple name like `myapp:dev`. However, to push the image to a **container registry** accessible to CI/CD, servers, or teammates, the image name must specify the **target repository** and, when needed, the **registry address**.

For example, after having a local image `demo/tag-lab:build`, we want to release version `1.0.0` to repository `team/tag-lab` at registry `registry.example.com`. The first step is:

```bash
docker tag demo/tag-lab:build registry.example.com/team/tag-lab:1.0.0
```

The `docker tag` command creates **a new name reference to an image already present in the local image store**. It **does not rebuild the image, change filesystem layers, modify the program, or automatically push data over the network**. Afterward, `docker push` is used to send the content to the registry.

```mermaid
flowchart LR
    A["Dockerfile + source"] -->|"docker build"| B["Image in Docker Engine"]
    B --> C["Local tag: demo/tag-lab:build"]
    B --> D["Target tag: registry.example.com/team/tag-lab:1.0.0"]
    C -.->|"docker tag: add reference"| D
    D -->|"docker push"| E["Registry: repository team/tag-lab, tag 1.0.0"]
    E -->|"docker pull"| F["Deployment environment Docker Engine"]
```

In the diagram, the two tags on the left point to the same image. **A tag is not a physical copy of an image**, and pushing one tag does not mean all other tags are published as well.

This is a key operation in the Docker delivery chain: build and test the artifact, name it for the right distribution destination, authenticate registry access, push the image, verify the published version, and then deploy in a controlled manner.

## 2. Structure of a full Docker image name

A name-based image reference typically has the form:

```text
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG]
```

Examples:

| Image name | Registry | Repository/namespace | Tag |
|---|---|---|---|
| `alpine:3.20` | Default Docker Hub | `library/alpine` | `3.20` |
| `myaccount/tag-lab:1.0.0` | Default Docker Hub | `myaccount/tag-lab` | `1.0.0` |
| `docker.io/myaccount/tag-lab:1.0.0` | Docker Hub (explicit) | `myaccount/tag-lab` | `1.0.0` |
| `ghcr.io/myorg/tag-lab:1.0.0` | `ghcr.io` | `myorg/tag-lab` | `1.0.0` |
| `registry.example.com/team/api:2.3.1` | `registry.example.com` | `team/api` | `2.3.1` |
| `localhost:5000/team/api:dev` | `localhost:5000` | `team/api` | `dev` |

Notes:

1. If no registry host is specified, Docker normally uses Docker Hub (`docker.io`). Names without a namespace like `alpine` are interpreted as official images in Docker Hub's `library`.
2. `registry.example.com` and `localhost:5000` here are **syntax examples**. For a push to succeed, the registry must actually exist, have proper connectivity, and your account must have write permission to the repository.
3. The `:` in `localhost:5000` is the **registry port**; the `:` after the repository name is the **tag separator**.
4. Repository names must follow registry/Docker rules and generally use lowercase letters; avoid uppercase in repository paths to prevent `repository name must be lowercase` errors.
5. If no tag is specified, Docker normally defaults to the `latest` tag for a name-based reference. `latest` **does not automatically mean the newest or safest version**.
6. A reference can also use a **digest** such as `repo@sha256:...`. A digest is a content-based identifier of a registry object, unlike a tag which can be reassigned.

### 2.1. A tag describes a version, not an immutable identity

Tags such as `1.0.0`, `2026-11-30`, `commit-abc1234`, or `staging` are all **names**, not a technical guarantee that bytes cannot change. Depending on permissions and registry policy, the same tag can be pushed again with a different image.

In a strict release workflow, you can tag by version or commit for human readability, **while also recording the digest** of the image/manifest after push. A registry may enforce tag immutability to prevent accidental overwrites.

## 3. `docker tag` syntax and actual behavior

Two equivalent forms:

```text
docker tag SOURCE_IMAGE[:TAG] TARGET_IMAGE[:TAG]
docker image tag SOURCE_IMAGE[:TAG] TARGET_IMAGE[:TAG]
```

Examples:

```bash
# Add a target name to prepare for push.
docker image tag demo/api:build registry.example.com/team/api:1.0.0

# Attach an additional label to the same image.
docker tag demo/api:build demo/api:test

# An existing image ID can be used as the source.
docker tag VERIFIED_IMAGE_ID demo/api:verified
```

In the third command, `VERIFIED_IMAGE_ID` is a placeholder to replace with a real image ID from `docker image ls` or `docker image inspect`.

`docker tag` runs against the image store of the **Docker Engine currently connected to the CLI**. If the source does not exist in this Engine, Docker reports an error; it does not automatically pull the source from a registry just because you know the name from another machine.

### 3.1. Same image ID, multiple tags

Suppose:

```bash
docker tag demo/api:build registry.example.com/team/api:1.0.0
docker image ls
```

Illustrative table (ID and size are examples):

```text
REPOSITORY                      TAG     IMAGE ID       SIZE
demo/api                        build   12ab34cd56ef   80MB
registry.example.com/team/api   1.0.0   12ab34cd56ef   80MB
```

Both rows share the same IMAGE ID because both tags reference the same local image object. **Docker does not duplicate 80 MB of layers just because a second tag is added.** Physical disk usage also depends on how the image store stores and shares layers.

### 3.2. `docker tag` is not a "move" rename operation

After running `docker tag SOURCE TARGET`, the `SOURCE` tag normally remains. If you want to remove the old name, you can use:

```bash
docker image rm demo/api:build
```

That command removes the old tag reference; as long as the image still has another tag pointing to it, Docker does not need to delete all referenced content. However, **do not arbitrarily delete images/tags in shared environments**: containers or automation using that reference may be affected when creating new instances.

Reassigning an **existing** tag can make that local tag point to a different image ID. Therefore, in team/CI workflows, verify the image ID and actively avoid accidentally reusing release names.

### 3.3. Tagging does not change an image's platform

If `demo/api:build` contains a `linux/amd64` image, running `docker tag ...:arm64` **does not turn an amd64 binary into arm64**. The `:arm64` suffix is merely a tag string you typed; it has no power to change architecture.

To publish properly for multiple platforms, you must build and provide manifests corresponding to `linux/amd64` and `linux/arm64`, typically using Buildx with a multi-platform index. Running `docker tag` on a local image does not create a multi-platform image index from binaries of different architectures.

## 4. Standard workflow: build → tag → login → push → verify

```mermaid
sequenceDiagram
    participant D as Developer/CI
    participant L as Docker Engine image store
    participant R as Container Registry
    D->>L: docker build -t demo/tag-lab:build .
    L-->>D: Image ID
    D->>L: docker tag demo/tag-lab:build REGISTRY/REPO:VERSION
    L-->>D: Add target tag for the same image
    D->>R: docker login REGISTRY
    R-->>D: Authenticate according to granted permissions
    D->>R: docker push REGISTRY/REPO:VERSION
    R-->>D: Manifest/tag/digest
    D->>R: buildx imagetools inspect REGISTRY/REPO:VERSION
    R-->>D: Stored manifest/platform info
```

Separating the steps helps diagnose issues:

- **Build error:** check Dockerfile, build context, dependencies, and BuildKit.
- **Tag error:** check the source image in the local Engine and target name syntax.
- **Login error:** check registry host, account, token, and network connectivity.
- **Push error:** check namespace, push permissions, connectivity/TLS, and registry policy.
- **Verify error:** check the newly pushed name/tag, digest, and available manifests.

## 5. Self-contained lab: building and tagging an image

This example uses `alpine:3.20` and a single Dockerfile with no application dependencies downloaded. Requires a working Docker CLI and Docker Engine. The **build/tag/inspect** steps can be done locally; the **push** step should only be performed when you have a real registry and valid permissions.

### 5.1. Create the Dockerfile

Create a directory `tag-lab` containing a `Dockerfile`:

```dockerfile
FROM alpine:3.20
WORKDIR /demo

# Prepare content at build time.
RUN printf 'Image da duoc dong goi va gan tag\n' > /demo/message.txt

# When running the container, print the content and exit.
CMD ["cat", "/demo/message.txt"]
```

The `RUN` instruction puts the file into an image layer; `CMD` records the default command configuration when the container starts. The image's tag does not alter this content.

### 5.2. Build once, run a test once

Inside the directory containing the Dockerfile:

```bash
docker build -t demo/tag-lab:build .
docker run --rm demo/tag-lab:build
docker image inspect demo/tag-lab:build \
  --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'
```

`docker run` is expected to print:

```text
Image da duoc dong goi va gan tag
```

Note: the base image `alpine:3.20` is a tag that can be updated. In strict reproducible workflows, pin the base by verified digest and record the platform rather than treating the lab example as a bit-for-bit stable build across all points in time.

### 5.3. Add a local target tag

Suppose your Docker Hub account is `yourdockerid`. **You must replace `yourdockerid` with a real username/namespace to which you have push permissions**:

```bash
docker tag demo/tag-lab:build docker.io/yourdockerid/tag-lab:1.0.0

docker image ls demo/tag-lab
docker image ls docker.io/yourdockerid/tag-lab
```

Docker typically displays these tags with the same IMAGE ID. To inspect both references precisely:

```bash
docker image inspect demo/tag-lab:build \
  --format '{{.Id}}'
docker image inspect docker.io/yourdockerid/tag-lab:1.0.0 \
  --format '{{.Id}}'
```

If `.Id` matches, both local references currently point to the same image config. Up to this point, **no image has been pushed to Docker Hub by the tag command**.

### 5.4. Log in to the registry and push the exact reference

For Docker Hub:

```bash
# Docker can use the login flow appropriate for your CLI version and account.
docker login

# Push only the created target tag.
docker push docker.io/yourdockerid/tag-lab:1.0.0
```

On Docker Hub, the namespace/repository must allow the authenticated account to write data; some workflows require creating the repository or granting permissions beforehand. Docker can reuse layers that already exist in the registry and only upload missing blobs.

**Do not run the push command verbatim with `yourdockerid`.** That is a placeholder for the learner's namespace; no account credentials or registry permissions are assumed.

In an organization using a private registry, the workflow is similar:

```bash
docker tag demo/tag-lab:build registry.example.com/team/tag-lab:1.0.0
docker login registry.example.com
docker push registry.example.com/team/tag-lab:1.0.0
```

`registry.example.com` is an illustrative hostname; replace it with a real registry and your team's proper permissions. Log in to the **registry host**, not the repository path `registry.example.com/team/tag-lab`.

### 5.5. Verify the published image

After a successful push to a repository you have access to:

```bash
docker buildx imagetools inspect docker.io/yourdockerid/tag-lab:1.0.0
```

`imagetools inspect` queries the manifest/index on the registry. Record the actual digest of the pushed artifact and supported platforms. Depending on how it was built/pushed, the tag may point to a single-platform manifest or an image index containing multiple manifests.

To test usability by others, pull on **an independent Docker Engine** or an intentional test environment:

```bash
docker pull docker.io/yourdockerid/tag-lab:1.0.0
docker run --rm docker.io/yourdockerid/tag-lab:1.0.0
```

If you run this on the exact same Engine that built it, `docker run` may still use the local image and **does not prove** the registry is serving the right image. Testing on an independent Engine or pulling by the recorded digest provides stronger evidence.

### 5.6. Clean up test tags

When you no longer need both local names:

```bash
docker image rm demo/tag-lab:build
docker image ls docker.io/yourdockerid/tag-lab
```

Only do this after ensuring you no longer need `demo/tag-lab:build`. Removing a local tag does not delete the image already pushed to Docker Hub/the registry, nor does it alter tags in the registry.

## 6. Specifying Docker Hub, GHCR, or a registry with a port

Choose the tag name according to the registry you have access to:

| Target registry | Example target reference | Notes |
|---|---|---|
| Docker Hub | `docker.io/yourdockerid/api:1.0.0` | Can be shortened to `yourdockerid/api:1.0.0`; requires permission on the Docker Hub namespace |
| GitHub Container Registry | `ghcr.io/yourorg/api:1.0.0` | Push permissions depend on package/repository and token/workflow |
| Private HTTPS registry | `registry.example.com/team/api:1.0.0` | Check DNS, TLS trust, and repository push permissions |
| Registry with custom port | `registry.example.com:5000/team/api:1.0.0` | The port belongs to the registry host part |
| Local test registry | `localhost:5000/team/api:dev` | `localhost` must resolve properly for the connected Docker Engine |

Syntactically corresponding commands:

```bash
docker tag demo/api:build ghcr.io/yourorg/api:1.0.0
docker tag demo/api:build registry.example.com:5000/team/api:1.0.0
docker tag demo/api:build localhost:5000/team/api:dev
```

Creating a tag **does not check whether the registry exists or whether you have access**. Docker will accept a tag with an unresolvable hostname; errors only surface when performing network operations like push/pull.

When using a self-hosted registry, prefer TLS/HTTPS with trusted certificates. "Insecure" HTTP registries are only suitable for certain controlled test environments and require Docker daemon configuration; **do not disable TLS verification in production just to bypass a push error**.

## 7. Push one tag or all tags?

`docker push` normally operates on the **specified target reference**:

```bash
docker push docker.io/yourdockerid/api:1.0.0
```

This command does not automatically publish other tags like `:dev`, `:test`, or `:stable` pointing to the same local image. If you want to push multiple tags to the registry, create and push each tag through a controlled process:

```bash
docker tag demo/api:build docker.io/yourdockerid/api:1.0.0
docker tag demo/api:build docker.io/yourdockerid/api:release-abc1234

docker push docker.io/yourdockerid/api:1.0.0
docker push docker.io/yourdockerid/api:release-abc1234
```

`release-abc1234` is only an example of a commit-linked tag; it does not prove that commit actually produced the build. In CI, obtain the SHA from the checked-out source and store it with provenance.

Docker also supports `docker image push --all-tags REPOSITORY` to push all local tags belonging to a specified repository. However, when a repository has experimental tags or tags not authorized for release, **explicitly pushing individual tags** avoids accidentally publishing unintended images/tags.

### 7.1. The `latest` tag can be misleading

`docker tag demo/api:build yourdockerid/api` is normally interpreted as adding the `latest` tag because no tag was specified. However:

- `latest` does not guarantee it was built most recently.
- `latest` can be overwritten by multiple pipelines/developer machines.
- Deployments relying solely on `:latest` make it hard to confirm which version actually ran.
- A running container does not automatically swap its image when a registry tag is updated.

For releases, use meaningful tags (version/commit), store digests, and deploy via controlled pinning/rollout mechanisms. `latest` can be handy for demos but does not replace a versioning policy.

## 8. Distinguishing local tag, registry tag, image ID, and digest

| Concept | Meaning | Is it immutable? |
|---|---|---|
| **Local image ID** | Usually the digest of the image config currently in the local image store | Config content is hash-identified, but a tag's pointer to an ID can change |
| **Local tag** | Name assigned by Docker Engine to an image in the local store | No; `docker tag` can reassign it |
| **Registry repository/tag** | Version name managed by the registry, pointing to a manifest or index | Usually mutable, unless the registry enforces immutability policies |
| **Manifest digest** | Content hash of a specific image's manifest | Content-addressed reference |
| **Image index digest** | Content hash of a multi-platform index/manifest list | Content-addressed reference |
| **Filesystem layer digest** | Content hash of a layer in a specific format/representation | Different from image ID and tag |

After tagging and pushing, these values are related but **should not be equated**. For example, a `linux/amd64` image built locally has an image ID; the registry manifest created upon push has its own digest. For multi-platform images, the registry tag can point to an index digest containing multiple child manifests.

### 8.1. How to inspect each level

```bash
# Local image level (tag must exist in the selected Engine).
docker image inspect demo/tag-lab:build \
  --format 'ID={{.Id}} RepoTags={{json .RepoTags}}'

# Registry level (repository/tag must actually exist and you must have read permission).
docker buildx imagetools inspect docker.io/yourdockerid/tag-lab:1.0.0
```

`.RepoDigests` in `docker image inspect` is sometimes useful, but it can be empty or differ depending on pull/push operations and image store type. **Do not infer all registry manifest details solely from a local image ID.**

### 8.2. Why not use `docker tag` to assign a custom digest name?

Tags are typically assigned **before push** using a name like `repo:1.0.0`. The digest is determined by the **actual manifest/index content exported to the registry**, so it is not an arbitrary string you pick like a tag name. Do not write `docker tag SOURCE repo@sha256:CUSTOM_STRING` to "set a digest".

For deployments requiring immutability, the typical flow is: push a controlled tag → obtain and verify the actual digest → store/pass the `repo@sha256:...` reference into the deployment manifest.

## 9. When is Buildx needed instead of just `docker tag`?

`docker tag` is suitable when **a specific image already exists in the local image store** and you only need to add a registry-appropriate name. However, certain scenarios require Buildx or manifest management tools:

### 9.1. Building and pushing multiple architectures at once

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.0.0 \
  --push .
```

The command above (requiring a real registry, access permissions, and a builder supporting those platforms) can build/push a **multi-platform image index**. It is not like attaching an `:arm64` tag to an amd64 image.

### 9.2. An image is already on the registry, and you want to add another tag remotely

If you want to attach a new tag to a **manifest/index already on the registry** without pulling all layers and pushing them back, you can use appropriate remote image management tools. For example, Buildx provides `imagetools create`:

```bash
# Illustrative syntax: the source must be a real, verified registry reference.
docker buildx imagetools create \
  --tag registry.example.com/team/api:stable \
  registry.example.com/team/api:1.0.0
```

Exact behavior depends on the registry, permissions, manifest/index type, and Buildx version; check the resulting digest, platforms, and provenance afterward. This is **not** a regular `docker tag` command because it interacts with a remote registry and metadata.

### 9.3. Promoting artifacts across environments

A sound CI/CD principle is to build an artifact, test it, and then **promote the exact approved artifact** between staging/production rather than rebuilding from source in each environment. Tags help operators read releases easily, while digests and provenance tell you precisely what content was approved.

If a registry enforces immutable tags, the workflow must use a new tag instead of trying to overwrite an already published tag. Promoting across different registries may require copying manifests/blobs and re-verifying the digest; local `docker tag` alone does not perform cross-registry copying.

## 10. Securing login credentials and push permissions

When working with private or public registries, protect access permissions:

1. **Authenticate to the right registry host.** Use `docker login` for Docker Hub; use `docker login REGISTRY_HOST` for private registries.
2. **Use least privilege.** CI accounts/tokens should only have push permissions to required repositories, with appropriate expiration/rotation and audit policies.
3. **Avoid putting passwords in CLI arguments.** Do not use `docker login -p PASSWORD` as it can leak via shell history or process listings.
4. **In automation, use a secret store and `--password-stdin`.** The example below assumes environment variables are securely provided by CI:

```bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" --password-stdin
```

Do not put real tokens into a Dockerfile, `ARG`, image layers, or logs. Disable shell tracing when handling secrets and use an appropriate credential helper to avoid storing plaintext in `config.json` where supported.

5. **Ensure trusted connections.** Verify DNS, TLS certificates, and registry policies; do not set a daemon to insecure registry just to bypass certificate issues in production.
6. **Evaluate images before pushing.** Scan dependencies, verify SBOM/provenance and signatures according to policy; do not treat a successful push as proof an image is secure.

Purely local `docker tag` normally does not require login. Permissions and connectivity only become an issue when interacting with a registry such as `push`/`pull` or querying private manifests.

## 11. Common errors and how to diagnose them

| Symptom | Possible cause | How to check/fix |
|---|---|---|
| `No such image` during `docker tag` | Source IMAGE is not in the current Docker Engine's image store | `docker image ls`, `docker context show`; build/pull the right source |
| `docker push` says `An image does not exist locally with the tag` | Local target tag not created yet or typo in repository/tag | `docker image ls`, re-run `docker tag SOURCE TARGET` |
| `denied: requested access to the resource is denied` | Missing push permission on namespace/repository or wrong target name | Check registry name, owner, and token/repository permissions |
| `unauthorized` or `no basic auth credentials` | Not logged in, expired token, or daemon/credential store lacks valid credentials | Log in to the right registry, inspect credential helper and permissions |
| `repository name must be lowercase` | Repository contains uppercase letters/invalid syntax | Follow lowercase naming rules for the repository |
| Accidentally pushed to Docker Hub | Missing registry host in target name | Use `registry.example.com/team/app:TAG` instead of `team/app:TAG` |
| `latest` was pushed but expected version is missing | Pushed without specifying a tag, accidentally using default `latest` | Specify `:VERSION` explicitly and verify existing tags |
| `docker tag` succeeded but image is missing on registry | Tag only creates a local reference, does not transfer over the network | Run `docker push` on the right target name, then verify on the registry |
| Pushed, yet `docker pull` reports manifest unknown | Wrong name/tag, incomplete push, different registry, or tag modified/deleted | `buildx imagetools inspect` with full reference, inspect repository |
| Push encounters TLS certificate error | Untrusted certificate/hostname mismatch or proxy error | Configure CA/TLS properly; do not disable TLS casually |
| `http: server gave HTTP response to HTTPS client` | Registry speaks HTTP while Docker client/daemon expects HTTPS | Use an HTTPS registry; local HTTP tests must be configured in a controlled way |
| Tag pushed, yet another host runs wrong architecture | Image only has a manifest for another platform | Check `imagetools inspect`, use Buildx to publish multi-platform |
| New tag rejected due to immutability | Registry forbids overwriting existing tags | Publish a new version tag, preserve approved digests |
| `docker image ls` on another machine does not show the tag | `docker tag` only affects the local Engine, does not sync across machines | Push/pull via registry or use an image distribution method |
| Push slow/fails due to network | Large blobs, unstable proxy/registry connection, quota or service limits | Check HTTP/error logs, layer sizes, quota, managed retries |
| Local IMAGE ID and registry digest differ | They are two different object digest types | Compare manifest/index, config, and image store at the right level |

### 11.1. Common observation commands

```bash
docker context show
docker image ls
docker image inspect demo/tag-lab:build \
  --format 'ID={{.Id}} RepoTags={{json .RepoTags}} OS={{.Os}} ARCH={{.Architecture}}'

# The reference below only works after an actual push.
docker buildx imagetools inspect docker.io/yourdockerid/tag-lab:1.0.0
```

When diagnosing a push, record the exact **hostname/repository/tag** (without secrets) and cross-check it against repositories your account has access to. An "image does not exist" error may come from mistyping a local tag; a "denied" error typically involves permissions or the target name, so troubleshoot at the appropriate layer.

## 12. Tagging rules for CI/CD and rollback

A usable strategy:

| Tag | Purpose | Things to note |
|---|---|---|
| `:1.4.2` | Human-friendly release version | Protect from overwrite if policy requires |
| `:commit-a1b2c3d` | Links to source revision | Tag is only trustworthy when CI verifies source SHA and provenance |
| `:rc-1.4.2` | Release candidate | Does not replace tests/digest/approval |
| `:staging` | Pointer for staging environment | Mutable, unsuitable as an immutable identifier |
| `:stable` | Pointer to organization-approved release | Needs restricted update permissions and digest history |
| `:latest` | Default/convenience tag for demos | Does not guarantee newest or production compatibility |

Recommended release workflow:

1. Build the image once from a controlled commit and dependencies; run tests.
2. Tag with version/commit for the **right target repository**, verify image ID and platform.
3. Authenticate to the registry with least-privilege credentials and push the **exact intended tag**.
4. Retrieve the actual exported digest, verify manifest, image vulnerabilities/SBOM, and provenance per policy.
5. Deploy using the digest or controlled immutable tags, keeping a release record for rollback.
6. To update a stable pointer tag, promote the approved artifact instead of rebuilding from different inputs.

The central point is **separating human-readable names from content identity**. Tags answer "under which repository/name is this image published?", whereas digests answer "which exact artifact was released?".

## 13. Self-check questions

1. Does `docker tag demo/api:build registry.example.com/team/api:1.0.0` create a new image or upload the image to the registry?
2. After creating the target tag, why does `docker image ls` usually display two rows with the same IMAGE ID?
3. In `localhost:5000/team/api:dev`, which part is the registry host/port, which is the repository, and which is the tag?
4. If you only run `docker tag demo/api:build team/api:1.0.0` without a registry host, which registry does Docker usually assume as the destination?
5. Why is a successful `docker login` not enough to conclude you have `docker push` permission to every repository?
6. Does `docker push repo:1.0.0` automatically push `repo:dev` pointing to the same image?
7. Can `docker tag` convert a `linux/amd64` image into `linux/arm64`? If not, what is the solution?
8. Why should you not deploy to production using only `:latest` without recording the digest?
9. Why does `docker run repo:1.0.0` on the same build machine not prove the image in the registry is right?
10. When receiving `requested access to the resource is denied`, what details should you check first?
11. If a registry forbids overwriting released tags, how should you adjust the release process?
12. What is the difference between image ID, manifest digest, and image index digest?

### Reference answers

- **Questions 1–2:** `docker tag` only adds a local name for the same image so IMAGE ID remains unchanged; push is a separate network operation.
- **Questions 3–4:** `localhost:5000` is the registry host/port, `team/api` is the repository, `dev` is the tag; omitting the registry host usually defaults to Docker Hub.
- **Questions 5–6:** Login authenticates identity, push permissions depend on the repo/token; pushing one tag does not automatically publish other tags.
- **Questions 7–8:** Tagging does not change ISA; build and push multi-platform images with Buildx. Digests pin the deployed artifact.
- **Questions 9–10:** Testing on an independent Engine/pulling by digest checks the registry better; check hostname, namespace, credentials, and repository permissions.
- **Questions 11–12:** Use a new version tag when immutable; image ID identifies local config, while manifest/index digests identify different registry objects.

**Conclusion:** `docker tag` is the step of **assigning an additional name and distribution path** to an existing image, not a build or push operation. The safe workflow is to identify the right registry/repository, assign meaningful version tags, authenticate permissions, push the exact reference, and then verify the manifest/digest before deployment. Understanding the boundary between local tags, registry tags, and digests helps prevent pushing to the wrong namespace, mixing up architectures, and rolling back to the wrong Docker image version.
