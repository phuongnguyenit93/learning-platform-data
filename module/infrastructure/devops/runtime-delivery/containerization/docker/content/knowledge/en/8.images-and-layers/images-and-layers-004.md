# Pulling, Listing, and Inspecting Images with `pull`, `image ls`, and `image inspect`

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **image**, **container**, **repository**, **tag**, **digest**, **image ID**, and filesystem **layers**.
- Use `docker pull` to fetch images from a registry, select versions by tag or digest, and select CPU/OS platforms when needed.
- Use `docker image ls` to list, filter, format, and read image information currently present on the Docker Engine.
- Use `docker image inspect` and Go templates to inspect image configuration, architecture, digests, filesystem layers, and default container startup settings.
- Distinguish what these commands **prove** from what requires additional verification, especially when optimizing builds or assessing supply-chain security.
- Diagnose common errors when pulling images, wrong platform, missing registry permissions, or wrong Docker context.

## 1. Where Do Images Sit in Docker Architecture?

A **Docker image** is a content package used as the basis for creating containers: it contains read-only filesystem layers and configuration metadata such as command, environment, working directory, user, and entrypoint. An image is not itself a running process.

A **container** is a runtime instance created from an image, adding process state, resource settings, networking, mounts, and a writable filesystem layer depending on the storage mechanism. One image can be used to create multiple containers.

~~~mermaid
flowchart LR
    A["Registry<br/>Stores repositories and image metadata/layers"] -->|"docker pull"| B["Docker Engine image store"]
    C["Docker CLI<br/>image ls / image inspect"] -->|"Docker API"| B
    B -->|"docker run / create"| D["Container A<br/>Image layers + writable layer"]
    B -->|"docker run / create"| E["Container B<br/>Image layers + writable layer"]
~~~

A `docker pull alpine:3.21` command instructs Docker Engine to fetch an image from a registry (or reuse existing data). **This command does not create or start a container.** A `docker image ls` command only inspects images in the **selected Docker Engine's image store**, not every image on the Internet.

When the Docker CLI uses a remote context, the image is pulled and stored on the **remote Docker Engine**. For example, after `docker --context staging pull alpine:3.21`, the image belongs to staging's image store; your local laptop does not automatically receive a copy just by running the command.

## 2. Understanding Image Reference Syntax: Registry, Repository, Tag, Digest

An image can be referenced in the form:

~~~text
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG]
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY@sha256:DIGEST_HEX
~~~

Parts in square brackets are optional. `DIGEST_HEX` represents an actual SHA-256 string provided by the registry; this is not a runnable command yet.

| Example | Meaning |
| --- | --- |
| `alpine:3.21` | Repository `alpine` on Docker Hub, tag `3.21`. |
| `nginx:stable-alpine` | Repository `nginx` on Docker Hub, tag named `stable-alpine`. |
| `myteam/api:1.4.2` | Repository `myteam/api` on Docker Hub, tag `1.4.2`. |
| `registry.example.internal:5000/team/api:1.4.2` | Private registry with explicit namespace and tag. |
| `alpine@sha256:<actual-digest>` | Pins the referenced content using a digest obtained from the registry. |

If the registry host is omitted, Docker defaults to Docker Hub (`docker.io`). For official images such as `alpine`, the default namespace is typically `library`. If the tag is omitted, Docker uses `:latest`: **"latest" is merely a tag name, not a guarantee that it is the newest, safest, or highest-numbered version**.

### Tags Can Change, Digests Represent Content

A repository can assign multiple tags to the same image, such as `1.4` and `stable`. Repository owners can update a tag to point to different content; using the same tag in two pulls at two different times does not guarantee identical bytes.

A `sha256:...` digest is a content-based identifier of a registry object such as a manifest or image index. Pulling by digest **fixes the referenced object** instead of letting a tag change silently. However:

- A digest does not prove the image was created by a trustworthy party, contains no vulnerabilities, or has been signed.
- The registry must still retain and serve that object; content by digest is not guaranteed to exist forever.
- Once you pin a digest, you must actively update the digest to receive new patches.
- For multi-platform images, a digest can point to an **image index** containing multiple per-platform manifests, or to a specific platform's manifest.

Therefore, tags are fine in learning environments, whereas deployments requiring exact reproducibility typically use digests combined with checks for provenance, vulnerabilities, signatures, and release policies.

## 3. How Do Multi-Layer Images Work?

An image is not necessarily a single tar file. Under the OCI/Docker model, a registry stores **manifests**, **image configurations**, and **layer blobs**. When pulling, the engine downloads the components required for the selected image/platform; content-addressed layers can be reused across multiple images.

~~~mermaid
flowchart TD
    T["Image name:tag"] --> I{"Image index<br/>if multi-platform"}
    I -->|"linux/amd64"| M1["Platform manifest amd64"]
    I -->|"linux/arm64"| M2["Platform manifest arm64"]
    M1 --> C["Image config<br/>Env, Cmd, Entrypoint, OS/Arch"]
    M1 --> L["Filesystem layers<br/>content and checksums"]
    M2 --> C2["Different image config"]
    M2 --> L2["Layers for arm64"]
~~~

Single-platform images can be referenced directly by manifest without an image index. Each platform typically has its own image config and layer set, though some data layers can be shared when their content matches.

For example, two application images built on the same Linux base image can reuse many base layers. When a layer is already in the image store, Docker can skip re-downloading that content.

**Distinguish three types of digests/IDs:**

| Value | Where Typically Seen? | What Does It Identify? |
| --- | --- | --- |
| **Image ID** | `docker image ls`, `.Id` in inspect | In the current image model, the SHA-256 digest of the **image config JSON**. |
| **Repository digest** | `docker image ls --digests`, `.RepoDigests` | A `repository@digest` reference to a manifest/index object on the registry; may be absent for locally built-only images. |
| **Layer DiffID** | `.RootFS.Layers` in inspect | Digest of the **uncompressed** filesystem layer content. Does not necessarily match the **compressed** layer blob digest on the registry. |

When comparing two fields, do not see the same `sha256:` prefix and assume they must be equal. **Image ID, manifest digest, and layer DiffID identify different objects.**

### Deleting a File in a Later Layer Does Not Shrink Earlier Layers

Dockerfile example:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /data && echo secret-example > /data/temp.txt
RUN rm /data/temp.txt
CMD ["sh"]
~~~

The file is no longer present in the final merged filesystem, yet the earlier layer's content can still exist in the image history/layers. Deleting in a later layer normally creates a hiding/deletion marker (whiteout) without reclaiming the full size of the old layer.

Consequently, do not place tokens, passwords, or confidential material in `RUN` or `COPY` and then delete them in the next layer. That is why Dockerfile optimization and supply-chain security must examine build history, layers, and how secrets enter builds.

## 4. Pulling Images with `docker pull`

Syntax:

~~~text
docker pull [OPTIONS] NAME[:TAG|@DIGEST]
docker image pull [OPTIONS] NAME[:TAG|@DIGEST]
~~~

`docker pull` is shorthand for `docker image pull`. Example:

~~~bash
# Pull an image with a specific tag from Docker Hub
docker pull alpine:3.21

# Equivalent full syntax
docker image pull alpine:3.21
~~~

Output typically describes the repository/tag, layers, digest, and download status. Abbreviated illustrative output:

~~~text
3.21: Pulling from library/alpine
...: Pull complete
Digest: sha256:<actual-digest-returned-by-registry>
Status: Downloaded newer image for alpine:3.21
docker.io/library/alpine:3.21
~~~

If the required image/layers are already in the store, Docker may report `Already exists` or `Image is up to date`. A success message does not mean every layer was re-downloaded. The digest in the example is a **placeholder**: never copy the line verbatim as a pinned digest.

### Important `pull` Options

| Syntax | Effect | When to Use |
| --- | --- | --- |
| `docker pull NAME:TAG` | Pulls the image pointed to by the tag, matching the engine's platform if unspecified. | Common workflow. |
| `docker pull NAME@sha256:...` | Pulls by actual digest. | When exact content reproducibility is required. |
| `docker pull --platform linux/amd64 NAME:TAG` | Selects a specific platform if supported by registry/engine. | When building/running for a different host CPU architecture; verify compatibility. |
| `docker pull --quiet NAME:TAG` | Reduces output verbosity. | Scripts needing concise output. |
| `docker pull --all-tags NAME` | Requests downloading all tags in the repository. | Special inspection cases; can download huge amounts of data. |

On an ARM64 host, `--platform linux/amd64` can pull an amd64 image, but **does not guarantee it can run on ARM64** without an appropriate emulation/compatibility mechanism. Additionally, how multiple platforms are stored in the local image store depends on the Docker Engine version and image store backend. Do not run `--all-tags` on large repositories just to inspect a single version.

### Switching Registries

~~~bash
# Sample reference to an internal registry; run only if the registry actually exists
docker pull registry.example.internal:5000/team/api:1.4.2
~~~

`registry.example.internal:5000` is the registry hostname/port, **not a URL prefixed with `https://`**. Docker uses the registry connection mechanism configured on the engine, typically over HTTPS.

For private registries, you may first need:

~~~bash
docker login registry.example.internal:5000
docker pull registry.example.internal:5000/team/api:1.4.2
~~~

Use only registries and accounts you are authorized for; do not put passwords into shell history with `docker login -p ...`. Prefer interactive login, credential helpers/stores, or CI secret mechanisms. `docker login` authenticates access; **it does not prove the image content is trustworthy**.

### Where Is the Image Stored When Using a Remote Context?

~~~bash
# These commands are illustrative assuming a staging context exists
docker --context staging pull alpine:3.21
docker --context staging image ls alpine
~~~

The image is stored on the Docker Engine that `staging` points to. Your local machine may not see that image:

~~~bash
docker --context default image ls alpine
~~~

`default` is not the only local context name on every machine, especially with Docker Desktop. Use `docker context ls` to identify the exact name. Pulling an image onto a remote Docker Engine also depends on **the network path, proxies, and registry permissions of that connection**, which do not necessarily match downloading files on your laptop.

## 5. Listing Images with `docker image ls`

Syntax:

~~~bash
docker image ls

# Equivalent forms
docker images
docker image list
~~~

Output typically includes:

~~~text
REPOSITORY   TAG     IMAGE ID       CREATED        SIZE
alpine       3.21    <short-id>     <age>          <size>
~~~

This is **illustrative output**; ID, age, and size values depend on the image/platform you pulled.

| Column | Correct Interpretation |
| --- | --- |
| **REPOSITORY** | Repository name in the image reference; may include namespace/registry. |
| **TAG** | Tag of the image reference present in the store. |
| **IMAGE ID** | Truncated form of the image ID; use `--no-trunc` to see the full value. |
| **CREATED** | Creation timestamp stored in image metadata, **not when it was just pulled**. |
| **SIZE** | Image size value displayed by Docker; layers can be **shared**, so do not sum rows to infer actual disk usage. |

### Listing, Filtering, and Formatting

~~~bash
# Find images associated with the alpine repository
docker image ls alpine

# View the digest column if registry data is present
docker image ls --digests

# Display full image IDs
docker image ls --no-trunc

# View only images matching a reference
docker image ls --filter "reference=alpine:3.21"

# Find untagged dangling images
docker image ls --filter "dangling=true"

# Return only image IDs
docker image ls --quiet

# Format output using a Go template
docker image ls --format 'table {{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.Size}}'
~~~

`--filter` can be passed multiple times to filter by supported conditions such as `reference`, `dangling`, and `label`. `docker image ls --all` expands the listing to include intermediate images or entries hidden from the default list, depending on the image store model and build backend.

### Distinguishing Untagged, Dangling, and Unused

When you see `<none>` in the repository or tag column, **do not rush to delete it**. It only indicates a missing name/tag reference; verify whether any containers or other images depend on it.

- **Untagged:** an image no longer has a tag on a reference; it may still have a digest or links to other objects.
- **Dangling:** a Docker filter criterion for images without useful references as evaluated by the engine; commonly appears after builds/tag updates.
- **Unused:** not referenced by any container. Not every unused image is listed by `dangling=true`.

`docker image prune`, and especially `docker image prune -a`, can reclaim data beyond what you are currently inspecting. On a shared host, **verify containers, build caches, and rollback needs first**. In this lab, use only listing commands; no pruning is needed.

### Is SIZE the Real Disk Space Occupied?

Do not sum the SIZE column across every row. Two tags can share the same image ID; different images can share layers. To inspect reclaimable storage usage, combine:

~~~bash
docker system df
docker system df --verbose
~~~

`docker system df` reports storage statistics for images, containers, local volumes, and build cache according to backend capabilities. Results also depend on the storage/daemon mechanism, so always cross-check host filesystem capacity when analyzing disk-full incidents.

## 6. Inspecting Metadata Deeply with `docker image inspect`

Syntax:

~~~text
docker image inspect [OPTIONS] IMAGE [IMAGE...]
~~~

Example:

~~~bash
docker image inspect alpine:3.21
~~~

The command returns a **JSON array** containing image metadata without starting a process. For a pulled image, commonly useful fields include:

| JSON Field | Meaning |
| --- | --- |
| `Id` | Full image ID, typically `sha256:...`. |
| `RepoTags` | Local `repository:tag` references pointing to the image. |
| `RepoDigests` | `repository@digest` references recorded by the engine; may be empty or vary by provenance/platform. |
| `Created` | Image creation timestamp in metadata. |
| `Os` / `Architecture` / `Variant` | Operating system, CPU architecture, and variant if present. |
| `Config.Env` | Default environment variables stored in the image. |
| `Config.Entrypoint` / `Config.Cmd` | Default startup configuration; can be overridden when creating a container. |
| `Config.WorkingDir` / `Config.User` | Default working directory and user; an empty value must not be assumed to mean unprivileged. |
| `Config.ExposedPorts` / `Config.Volumes` | Port and volume path declarations in image metadata; **not published ports or created volumes**. |
| `RootFS.Layers` | List of DiffIDs of uncompressed filesystem layers. |
| `Size` | Image size value according to Docker Engine; display may vary by backend. |

Fields may be missing or differ depending on image, backend, image store, and Docker version. Never write scripts assuming every image has `RepoDigests[0]` or a non-empty `Config.Cmd`.

### Using Go Templates Instead of Reading Long JSON

~~~bash
# Identity and platform
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' alpine:3.21

# Existing references
docker image inspect --format 'TAGS={{json .RepoTags}}' alpine:3.21
docker image inspect --format 'DIGESTS={{json .RepoDigests}}' alpine:3.21

# Default runtime config
docker image inspect --format 'USER={{.Config.User}} DIR={{.Config.WorkingDir}}' alpine:3.21
docker image inspect --format 'ENTRYPOINT={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' alpine:3.21
docker image inspect --format 'ENV={{json .Config.Env}}' alpine:3.21

# List of filesystem layers
docker image inspect --format 'LAYERS={{json .RootFS.Layers}}' alpine:3.21
~~~

`--format` uses Go templates. The `json` function outputs arrays/objects in JSON syntax instead of a hard-to-parse default representation. In Bash and PowerShell, many examples use single quotes to preserve `{{...}}` literally; if running in Windows `cmd.exe`, quoting rules differ, so use double quotes or check how the shell passes strings.

If you need a single field for scripting:

~~~bash
docker image inspect --format '{{.Id}}' alpine:3.21
docker image inspect --format '{{.Architecture}}' alpine:3.21
~~~

### Why Not Use Generic `docker inspect` for Everything?

`docker inspect` can query containers, images, networks, volumes, and many other object types. If names collide, relying on the default object type can cause confusion. To inspect an image, prefer **`docker image inspect IMAGE`** or **`docker inspect --type=image IMAGE`**.

Comparison example:

~~~bash
# View image metadata
docker image inspect alpine:3.21

# Inspect only objects of type image
docker inspect --type=image alpine:3.21
~~~

A **container** object has runtime fields such as `HostConfig`, `State`, `NetworkSettings`, mounts, and resource limits. Image metadata **does not prove** whether a specific container is running, publishing ports, or launched with `--privileged`.

## 7. What Does `image inspect` Tell You About Application Runnability?

### 7.1. Default Config Does Not Equal Runtime Config

Suppose an image has:

~~~json
{
  "Config": {
    "User": "10001:10001",
    "WorkingDir": "/app",
    "Entrypoint": ["/app/server"],
    "Cmd": ["--port", "8080"],
    "ExposedPorts": {"8080/tcp": {}}
  }
}
~~~

This is an **illustrative JSON snippet**. When creating a container:

- `docker run --user 20000:20000` can override the default user.
- `docker run -p 18080:8080` creates a host port binding; `ExposedPorts` in the image does not publish ports on its own.
- `docker run -e MODE=production` can add/override environment variables.
- `docker run --entrypoint ...` can replace the entrypoint.
- Compose can supply command, user, volumes, and other runtime options.

Therefore, `docker image inspect` is suitable for reading the **default startup contract**, whereas `docker container inspect` is used to see **what is actually configured for the container**.

### 7.2. Investigating Architecture Mismatch Errors

Suppose an image was built for ARM64 but deployed on an AMD64 host without suitable emulation. Inspect commands help compare:

~~~bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' image-name:tag
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Replace `image-name:tag` with the real name. If the results differ, verify whether the image has a manifest for the right platform and whether the runtime/host supports it. `docker pull --platform linux/amd64 image-name:tag` succeeds only if the registry has that variant and the backend supports it; it **does not automatically recompile binaries**.

On newer Docker Engines supporting multi-platform local image stores and compatible APIs, `docker image inspect --platform linux/amd64 IMAGE` can inspect a specific variant (API 1.49+); on older backends or images lacking that variant, the command may return an error. In complex cases, distinguish the **image index on the registry** from **the platforms stored locally**.

## 8. Relationship Between `image inspect`, `history`, and Layers

To understand why an image is large or contains a particular file, `docker image inspect` provides layer DiffIDs, but does not tell you how much data each build instruction added. Combine it with:

~~~bash
docker image history alpine:3.21
docker image history --no-trunc alpine:3.21
~~~

`docker image history` displays build history entries and associated sizes. **Not every history entry corresponds to a distinct filesystem layer**: some only alter metadata such as `ENV`, `CMD`, or `LABEL`. Conversely, displayed layer sizes and actual disk consumption also depend on compression, layer sharing, and image storage implementation.

| Question | Starting Tool | Output Limitations |
| --- | --- | --- |
| How many filesystem layers does the image have? | `docker image inspect --format '{{json .RootFS.Layers}}' IMAGE` | The DiffID list alone does not identify which Dockerfile line created each layer. |
| Which layer mainly increased image size? | `docker image history IMAGE` | History may be generated by the builder or metadata and does not always map 1-to-1 to layers. |
| How much space do multiple images share? | `docker system df --verbose` | Calculation depends on image store and build cache. |
| Does the image match the target platform? | `docker image inspect` and registry metadata | Valid only for the inspected image/platform; does not prove the app runs properly. |
| Does the image contain secrets or vulnerabilities? | Separate image scanning/SBOM/security policies | `inspect` only displays metadata, not a complete scan. |

When optimizing Dockerfiles/BuildKit, avoid treating layer count as the sole metric. Evaluate **layer contents, cache reuse, actual size, build speed, and sensitive data exposure**.

## 9. Complete Hands-On: `pull` → `ls` → `inspect`

The following lab requires no container creation—only pulling and observing an image. Prerequisites: Docker CLI connected to a Linux Docker Engine, registry access, and sufficient disk space. Use `alpine:3.21` for consistent examples.

### Step 1 — Confirm Target Docker Engine

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
~~~

This is an important step if you previously switched context to another environment: `pull` stores the image on the selected engine. In production environments, only pull images via authorized procedures.

### Step 2 — Pull and Confirm the Image

~~~bash
docker pull alpine:3.21
docker image ls --filter "reference=alpine:3.21"
docker image ls --digests alpine
~~~

Observe:

- After pulling, a row for `alpine 3.21` normally appears in the local listing.
- The `CREATED` field may be older than the current time because it reflects when the image was built.
- If multiple tags share an image ID, they can reference the same content without re-downloading duplicate layers.
- The `DIGEST` column may show `<none>` in certain situations; when cross-checking, inspect both `RepoDigests` via inspect and registry info.

### Step 3 — Inspect Identity, Platform, and Configuration

~~~bash
docker image inspect --format 'ID={{.Id}}' alpine:3.21
docker image inspect --format 'OS={{.Os}} Arch={{.Architecture}}' alpine:3.21
docker image inspect --format 'RepoTags={{json .RepoTags}}' alpine:3.21
docker image inspect --format 'RepoDigests={{json .RepoDigests}}' alpine:3.21
docker image inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' alpine:3.21
docker image inspect --format 'Layers={{json .RootFS.Layers}}' alpine:3.21
~~~

From your actual output, answer: which OS/architecture does the image use; how many DiffIDs are in `RootFS.Layers`; which tags point to it; are any repository digests recorded; what is the default `CMD`?

### Step 4 — Compare Size and History

~~~bash
docker image ls alpine
docker image history alpine:3.21
docker system df
~~~

Do not conclude "bytes stored on disk by the image" with simple addition. Multiple images can share layers, and multiple Docker Engine objects share storage space.

### Step 5 — Observe the Difference Between Tag and ID

To see that a tag is a reference, attach **a separate local tag**:

~~~bash
docker image tag alpine:3.21 alpine:lab-image-inspect
docker image ls alpine
docker image inspect --format 'ID={{.Id}} Tags={{json .RepoTags}}' alpine:lab-image-inspect
~~~

You will typically see `alpine:3.21` and `alpine:lab-image-inspect` share **the same image ID**. Creating a new tag does not duplicate all filesystem layers.

Remove **only the lab tag** when finished:

~~~bash
docker image rm alpine:lab-image-inspect
docker image ls alpine
~~~

`docker image rm` may untag a reference rather than immediately deleting layers still referenced elsewhere. This lab **does not require removing `alpine:3.21`**, does not use `prune`, and does not touch images serving other workloads.

## 10. Reproducible Deployments Using Digests

A digest-pinning workflow can be performed as follows:

1. Pull the image using the chosen tag from a trusted registry.
2. Run `docker image inspect --format '{{json .RepoDigests}}' IMAGE` to see the repository digest recorded by the engine.
3. Verify that the digest matches the **registry, repository, manifest/index, and platform** you intend to deploy.
4. Write the `repository@sha256:actual-digest` reference into your Dockerfile/Compose/release manifest.
5. When new patches are needed, run the image evaluation process and **intentionally update the digest**.

Example Compose configuration with **a non-executable placeholder**:

~~~yaml
services:
  api:
    image: registry.example.internal/team/api@sha256:<actual-digest-hex>
    restart: unless-stopped
~~~

A Dockerfile can also pin its base image:

~~~dockerfile
# Replace with a verified digest; do not use the placeholder verbatim
FROM alpine@sha256:<actual-digest-hex>
WORKDIR /app
COPY . /app
CMD ["sh"]
~~~

Digests ensure the retrieved object matches the hash, **without certifying who published it**, whether it was vulnerability-scanned, or whether it contains secrets. For supply-chain management, add publisher/signature or provenance verification, SBOM checks, and patch update policies.

## 11. Troubleshooting Common Errors

| Symptom | Causes to Check | How to Verify / Fix |
| --- | --- | --- |
| `pull access denied` or `repository does not exist` | Wrong repository/namespace, private registry, missing permissions or credentials. | Verify image name, registry, `docker login` with an authorized account. |
| `manifest unknown` or `not found` | Tag/digest does not exist in that repository, was changed, or was deleted. | Check name and manifest/digest against a trusted registry. |
| `no matching manifest for linux/arm64...` | Registry lacks an image for the engine's platform. | Check manifests/platforms; pick a supported image or build for the right platform. |
| `exec format error` when running container | Binary/architecture incompatible with host/runtime; also possible invalid executable/shebang format. | Inspect `Os`/`Architecture`, binary, platform, and emulation support. |
| `unauthorized: authentication required` | Not authenticated or token expired/wrong scope. | Check credential helper, pull permissions, registry policies. |
| `x509: certificate signed by unknown authority` | Docker daemon does not trust the registry's CA or TLS misconfiguration. | Configure registry CA/trust properly per policy; do not disable TLS verification recklessly. |
| `i/o timeout`, `context deadline exceeded` | DNS/proxy/firewall/network issue or slow registry. | Check Docker Engine networking, daemon proxy, DNS, registry, and retries. |
| `no space left on device` | Disk/image store full; layers/cache consuming space. | `docker system df --verbose`, host metrics; clean up systematically. |
| Pull succeeds but `docker image ls` shows nothing locally | Pull ran under a different context or daemon. | `docker context show`, `docker info`, check for `--context` or `DOCKER_HOST`. |
| `image inspect` reports `No such image` | Image not in target image store, typo in tag/digest, or only in registry. | `docker image ls`, check context, pull exact reference. |
| Two machines have same tag but different image IDs | Tag changed over time or machines pulled different platforms. | Compare `RepoDigests`, platform, image config ID, and pull timing. |
| `RepoDigests` empty after local build | Image has not been pulled/pushed with a recorded registry digest. | Do not invent fake digests; if a registry reference is needed, push/pull and verify. |
| Image larger than expected | Redundant layers, heavy files deleted in later layers, cache, base image. | `docker image history`, inspect layers, check Dockerfile and BuildKit. |

### Ordered Troubleshooting Workflow

1. **Identify the daemon**: `docker context show`, `docker info`, especially when working across local/staging/production environments.
2. **Verify the exact reference**: registry, namespace, repository, tag vs. digest, and platform.
3. **Separate connectivity errors from content errors**: TLS/network/auth messages vs. `manifest unknown` or platform errors.
4. **Check if the image is already in the store**: `docker image ls`, `docker image inspect`.
5. **Observe and save evidence**: image ID, RepoDigests, platform, CLI logs, registry info.
6. **Fix the right layer**: credentials, CA/proxy, image name, platform, or build method; avoid broadening Docker Engine permissions just to make one pull command work.

## 12. Security Limitations of These Three Commands

`pull`, `image ls`, and `image inspect` are very useful for **image availability and identification**, but their scope is limited.

**They tell you:** whether the image was pulled; which names/tags/digests are recorded; image ID, architecture, DiffID layers, and default metadata configuration.

**They do not by themselves prove:**

- That the image has no CVEs, malware, or secrets in its filesystem layers.
- That the image was produced by the expected publisher or has a valid supply-chain signature.
- That the base image has the latest security patches or compatible packages.
- That a specific container has user namespaces, read-only rootfs, seccomp, or proper runtime privileges enabled.
- That the application starts successfully or its endpoints are truly ready to serve.

For secure operations, combine image scanners, SBOM/provenance verification, image source policies, CI/CD testing, and least-privilege runtime configurations. For Dockerfile/BuildKit, image metadata is the first step in checking size, caching, and packaged components.

## 13. Self-Check Exercises

**Question 1.** You run `docker pull nginx` without specifying a tag. Which tag does Docker choose? Is it guaranteed to be the newest release by version number?

*Hint:* Docker selects the `latest` tag by default. This is merely a tag name managed by the publisher, with no guarantee of being the newest or safest.

**Question 2.** `docker image ls` displays two lines `alpine:3.21` and `alpine:lab-image-inspect` with the same IMAGE ID. Does that mean double the disk space is occupied?

*Hint:* No. Two tags can point to the same image config and the same layers; summing the SIZE column double-counts.

**Question 3.** The `RootFS.Layers` field has a SHA-256 different from `Id`. Is this an integrity error in the image?

*Hint:* No. `Id` is normally the digest of the image config; `RootFS.Layers` contains DiffIDs of uncompressed filesystem layers. Those are different objects.

**Question 4.** A developer pulls an image using the `staging` context but does not see the image on their laptop. What should be checked first?

*Hint:* The image store resides on the Docker Engine selected by the context. Check `docker context show` and list images on the right daemon.

**Question 5.** `docker image inspect` shows `ExposedPorts={"8080/tcp":{}}`. Can you conclude port 8080 is open to the Internet?

*Hint:* No. That is image metadata; inspect container/runtime networking and port bindings to confirm.

**Question 6.** A registry updates the `stable` tag from image A to image B. Can two machines pulling `stable` at different times run different images?

*Hint:* Yes. Tags are mutable references. Digest pinning and platform verification ensure content reproducibility.

**Question 7.** Why should you not run `docker image prune -a` just to delete one lab tag?

*Hint:* `prune -a` has a broad cleanup scope and can remove images unreferenced by containers even if needed for rollback or builds. Use `docker image rm alpine:lab-image-inspect` to remove only the lab tag.

**Question 8.** Does pulling an image by digest guarantee it contains no CVEs?

*Hint:* No. Digests identify content, not security posture. Scanning, provenance checks, and patching when fixes are released are still required.

## 14. Knowledge Summary

In Docker, **`pull` brings image content from a registry into the selected Docker Engine's image store**; **`image ls` answers which images/tags are currently present and supports filtering/listing**; and **`image inspect` provides detailed metadata about identity, platform, startup configuration, and filesystem layers**. Do not confuse images with containers, or image IDs with registry digests and layer DiffIDs.

In real deployments, combine all three commands in an evidence-based sequence: identify the right engine → pull the right reference → list to confirm → inspect metadata → verify compatibility and security further. This is the foundation for authoring Dockerfiles, optimizing BuildKit builds, configuring Compose, and governing images safely across environments.

## Official References

- [Docker Docs — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): pull syntax, tags, digests, and platforms.
- [Docker Docs — docker image ls](https://docs.docker.com/reference/cli/docker/image/ls/): listing, filtering, digests, and formatting.
- [Docker Docs — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): image metadata, Go template formatting, and platform options.
- [Docker Docs — docker image history](https://docs.docker.com/reference/cli/docker/image/history/): image history and layer information.
- [Docker Docs — docker system df](https://docs.docker.com/reference/cli/docker/system/df/): Docker disk usage statistics.
- [Docker Docs — Docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): repositories, tags, and image references.
