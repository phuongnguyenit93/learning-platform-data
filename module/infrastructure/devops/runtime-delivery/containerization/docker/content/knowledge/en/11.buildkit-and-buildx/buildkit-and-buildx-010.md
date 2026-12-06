# Exporting Results to Local Image Store, Registry, or Filesystem

## 1. A Successful Build Does Not Guarantee the Image Is in Docker Engine

With traditional Docker Engine, many users are accustomed to:

```bash
docker build -t demo/web:1 .
docker run --rm demo/web:1
```

Build results are normally placed into the **image store of the connected Docker Engine**, allowing immediate use with `docker run`. However, when using **BuildKit** through **Docker Buildx**—especially builders using the `docker-container` driver or remote builders—a successful build **does not automatically mean** the image has been loaded into the local Docker Engine image store.

Buildx supports multiple ways to **export build results**:

1. **Local image store:** load an image into Docker Engine so `docker images`, `docker inspect`, and `docker run` can use it.
2. **Container registry:** push images/manifests to a registry so CI/CD or other hosts can pull by name, tag, and digest.
3. **Filesystem:** export the root filesystem as a directory or tar, or package the image as a Docker/OCI tar archive for storage, handoff, or inspection.

The export destination is part of the release workflow; choosing the wrong destination can result in a builder reporting `DONE` while `docker run` reports image not found, or producing plain files instead of a runnable image with launch metadata.

```mermaid
flowchart TD
    A["Dockerfile + build context"] --> B["Buildx orchestrates BuildKit builder"]
    B --> C["Build cache / builder internal result"]
    C --> D{"Choose output exporter"}
    D -->|"--load / type=docker"| E["Local Docker image store"]
    D -->|"--push / type=registry"| F["Container registry"]
    D -->|"type=local / type=tar"| G["Directory or tar of root filesystem"]
    D -->|"type=oci / type=docker,dest"| H["Image archive file"]
    E --> I["docker run, docker image inspect"]
    F --> J["docker pull, buildx imagetools inspect"]
    G --> K["Read/copy artifacts as ordinary files"]
    H --> L["Store, transfer, or import appropriately"]
```

**Separate two concepts:** *build cache* is used to reuse build steps; *output artifact* is the result delivered to Docker Engine, a registry, or the filesystem. `--cache-to` does not replace `--push`, and a build sitting in cache does not automatically become a runnable image on another Docker Engine.

## 2. Roles of BuildKit, Buildx, Builder Drivers, and Image Stores

**BuildKit** is the component that resolves build steps, manages cache, layer data, and exporters. **Buildx** is the Docker CLI extension for selecting builders, platforms, and output types.

Starting inspection commands:

```bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
docker context show
docker info
```

Information to check:

| Concept | Question to answer | Why does it matter? |
|---|---|---|
| **Docker context** | Which Docker Engine is the Docker CLI connected to? | `docker image ls` may be querying a different daemon than you think. |
| **Builder** | Which builder is Buildx using? | Different builders maintain separate caches and support different outputs. |
| **Driver** | `docker`, `docker-container`, or a remote driver? | Determines default export behavior and available exporters. |
| **Image store** | Which image store type does Engine use? | Affects ability to store multi-platform manifests/indexes. |
| **Platform** | Building for `linux/amd64`, `linux/arm64`, or multiple platforms? | Format and destination must match the generated platform set. |

### 2.1. The `docker` Driver

A builder using the `docker` driver is integrated with Docker Engine, so builds typically put results directly into that Engine's image store. Many `docker build` commands behave this way. Still, exporter and multi-platform support depend on the Docker Engine version and image store type; **do not infer capabilities from the driver name alone**.

### 2.2. The `docker-container` Driver

The `docker-container` driver runs the BuildKit daemon inside a separate container. Build cache lives in the builder environment; without selecting an exporter, results may stay solely in the builder cache and **will not appear under `docker image ls`**. Buildx typically warns when building with this driver without specifying an output.

Example of deliberately creating a lab builder (run only when needed, avoiding name collisions with existing builders):

```bash
docker buildx create --name export-lab --driver docker-container --use
docker buildx inspect --bootstrap
docker buildx ls
```

Creating a builder with `--use` changes Buildx's active builder selection; record the previous selection before switching, especially on shared machines. In versions supporting the `default-load=true` driver option, a `docker-container` builder can be configured to auto-load results; always inspect the actual builder configuration. When finished practicing, switch back to your original builder via `docker buildx use PREVIOUS_BUILDER_NAME`.

### 2.3. Engine Image Store vs. Builder Cache Store

Suppose you run:

```bash
docker buildx build -t demo/web:lab .
docker image ls demo/web
```

If the active builder is `docker-container` without auto-load enabled, the first command succeeds yet the second shows no tag. **Do not conclude the build failed or cache was lost.** Determine the desired export destination and pass `--load`, `--push`, or `--output` accordingly.

## 3. Three Export Categories and How to Choose

| Goal | Common invocation | Result | Verification |
|---|---|---|---|
| Test image on local Docker Engine | `docker buildx build --load -t demo/app:dev .` | Loads image into Engine's image store | `docker image inspect`, `docker run` |
| Release image to multiple hosts | `docker buildx build --push -t registry.example.com/team/app:1 .` | Pushes image/index to registry | `docker buildx imagetools inspect`, pull from another host |
| Extract built files only | `--output type=local,dest=./out` | Directory containing resulting filesystem | Inspect contents of `out` directory |
| Export filesystem as tar | `--output type=tar,dest=./rootfs.tar` | Tar of root filesystem, not a Docker image archive | `tar -tf rootfs.tar` |
| Handoff Docker image archive | `--output type=docker,dest=./image.tar` | Tar holding image and metadata for Docker loader | `docker load -i image.tar` (for compatible artifacts) |
| Handoff OCI image layout | `--output type=oci,dest=./image.oci.tar` | Tar of an OCI image layout | Inspect `oci-layout`, `index.json`, and blobs |
| Export image with explicit options | `--output type=image,name=...,push=true` | Image exporter with optional push | Inspect registry/image store per configuration |

`--load` is convenient shorthand for **`docker`-type output loaded into the image store**, while `--push` corresponds to **`registry`-type output** (essentially the image exporter with `push=true`). These two flags are not different "source build modes"; they select **where results go** after the builder finishes.

**Caution:** Not every driver, image store type, or exporter/platform combination supports every example. Run `docker buildx inspect --bootstrap` and read Buildx notices before adjusting builders or switching to registry exports.

## 4. Unified Hands-On Practice: One Dockerfile, Multiple Outputs

This example uses a **three-stage** Dockerfile so a single build graph produces both an HTTP-serving image and a small file artifact. No source code or dependencies outside base images are needed. Docker Engine and Buildx must be running, and a registry reachable to pull base images if uncached.

Create directory `export-lab`:

```text
export-lab/
├── Dockerfile
└── .dockerignore
```

Contents of `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: generate content via a RUN step.
FROM alpine:3.20 AS prepare
RUN mkdir -p /out \
    && printf 'Hello from Buildx export\n' > /out/index.html

# Stage 2: artifact-only stage without an entire OS.
FROM scratch AS artifact
COPY --from=prepare /out/index.html /index.html

# Final stage: runnable image serving the file from artifact stage.
FROM python:3.13-alpine AS runtime
WORKDIR /site
COPY --from=artifact /index.html /site/index.html
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/site"]
```

Contents of `.dockerignore`:

```dockerignore
# Avoid sending previous build outputs back into context.
exported/
*.tar
*.oci.tar
.git/
.env
**/.env
```

Role of each stage:

1. `prepare` generates HTML content at build time. File output does not vary across runs if base image and toolchain are controlled.
2. `artifact` starts `FROM scratch` and copies solely `index.html`. Exporting with `type=local` or `type=tar` yields only the needed artifact without Alpine's OS files.
3. `runtime` runs a Python HTTP server and copies the exact same file from `artifact`. It is the **default target stage** because it appears last in the Dockerfile.

In the examples below, run commands from inside `export-lab` and adapt names/destinations to your environment. Base image tags here are for lab use; a production pipeline should pin base images by digest and control platforms, dependencies, and metadata.

## 5. Destination 1: Loading an Image into Local Docker Engine with `--load`

```bash
docker buildx build \
  --platform linux/amd64 \
  --load \
  -t demo/buildx-export:local \
  .
```

This builds the final stage (`runtime`) and **loads the image into the image store of the Docker Engine connected to Buildx**. It suits the dev loop: build → test via Docker CLI → edit source/Dockerfile → rebuild.

Verify:

```bash
docker image ls demo/buildx-export
docker image inspect demo/buildx-export:local \
  --format 'ID={{.Id}} Cmd={{json .Config.Cmd}}'
docker run -d --rm --name buildx-export-web \
  -p 127.0.0.1:8080:8080 demo/buildx-export:local
curl http://127.0.0.1:8080/
docker stop buildx-export-web
```

Expected HTTP output:

```text
Hello from Buildx export
```

`-p 127.0.0.1:8080:8080` binds the host port to loopback for the lab. On Windows PowerShell, test with `curl.exe` or `Invoke-WebRequest`; trailing `\` line continuations in examples are POSIX shell syntax, not PowerShell.

### 5.1. What Happens with Multi-Platform Builds?

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  --load -t demo/buildx-export:multi .
```

This command **can fail** on a Docker Engine using the classic image store that cannot load a multi-platform manifest list/index via this exporter. Docker Engine configurations using the **containerd image store** can support this capability.

On environments where local multi-platform loading is unverified:

- Pick **a single platform** matching the host when using `--load`.
- Use `--push` to send the index and per-platform manifests to a multi-platform-capable registry.
- Or export to a compatible archive format and import into a supporting image store.

Do not assume that because BuildKit can **build** multiple platforms, the local Docker Engine can automatically **load and run** all variants.

### 5.2. Do Not Confuse the Docker Context When Loading Images

`docker image ls` and `docker run` query the Engine of the active Docker context. If you switched `docker context use ...` or the builder points elsewhere, the image may live on another Engine. Check `docker context show`, `docker buildx ls`, and `docker image inspect` against the exact endpoint before assuming an error.

## 6. Destination 2: Exporting Images to a Registry with `--push`

A registry distributes images for CI/CD, deployment hosts, and other environments. The syntax example below uses a **fictional registry hostname** and will not push successfully without a real registry and valid permissions.

```bash
# Log in only to registries you administer or are authorized to use.
docker login registry.example.com

docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/buildx-export:1 \
  --push \
  .
```

The builder must be able to build each platform (native nodes, cross-compilation, or configured emulation). On success, the exporter creates/pushes blobs, manifests, and optionally an image index in the supported format. A single registry tag can point to an index spanning multiple architectures.

Verify from the registry:

```bash
docker buildx imagetools inspect registry.example.com/team/buildx-export:1
```

Once an accessible release is published, another host can pull the matching platform:

```bash
docker pull --platform linux/amd64 \
  registry.example.com/team/buildx-export:1
docker image inspect registry.example.com/team/buildx-export:1 \
  --format 'ID={{.Id}} Architecture={{.Architecture}}'
```

### 6.1. `--push` Does Not Load the Image into Local Docker Engine

A build with `--push` alone finishes without leaving that tag in the local Docker Engine image store. That is normal: **the export target is the registry**. To run it locally, pull it back from the registry (after verifying contents) or run a separate build with `--load`.

For production images, record the **actual digest** returned by the registry alongside provenance/SBOM and verification policies, rather than relying solely on mutable tags. Referencing an approved digest ensures every environment deploys the exact same artifact instead of rebuilding from a floating tag.

### 6.2. Explicit Exporter Configuration

Two equivalent ways to express pushing an image:

```bash
docker buildx build \
  --output=type=registry \
  -t registry.example.com/team/buildx-export:1 \
  .

docker buildx build \
  --output=type=image,name=registry.example.com/team/buildx-export:1,push=true \
  .
```

`type=registry` is convenient shorthand equivalent to the image exporter with `push=true` in normal usage. When additional exporter options or custom infrastructure settings are needed, `--output=type=image,...` makes the configuration explicit.

**Never push to repositories you are not authorized to use.** This lesson only illustrates commands; no live registry or credentials are provided.

## 7. Destination 3: Exporting Root Filesystem to a Directory with `type=local`

Use this when the goal is **files produced during the build**, rather than a runnable container image.

```bash
docker buildx build \
  --target artifact \
  --output=type=local,dest=./exported \
  .
```

Because stage `artifact` builds `FROM scratch` with only `/index.html`, the output is typically:

```text
exported/
└── index.html
```

Inspect:

```bash
cat ./exported/index.html
```

Expected output is `Hello from Buildx export`. The file is written **to the filesystem writable by the Buildx client/exporter**, and does not create a Docker image runnable with `docker run demo/buildx-export:...`.

**Important difference:** `type=local` exports the **merged root filesystem of the selected stage**, not only files created by the final `RUN` instruction. Using `--target runtime` on a Python base image would export Python's entire OS filesystem into the destination directory—rarely what you want when extracting an artifact.

### 7.1. Protecting the Destination Directory

- Pick a destination directory containing no important files; the exporter can write or overwrite matching paths.
- Place outputs **outside the build context** or list the output directory in `.dockerignore` so subsequent builds do not pull prior outputs back in as inputs.
- Never export a stage filesystem holding secrets or proprietary files into a publicly shared directory.
- When doing multi-platform builds with the local exporter, verify how the builder structures files per platform; outputs may be nested inside platform subdirectories to avoid collisions, depending on exporter settings.

## 8. Exporting Filesystem as a Tarball with `type=tar`

`type=tar` creates **a tar archive of the root filesystem**, suited for handing off a file tree to another tool:

```bash
docker buildx build \
  --target artifact \
  --output=type=tar,dest=./artifact-rootfs.tar \
  .

tar -tf ./artifact-rootfs.tar
```

The tarball contains `index.html` (exact path display depends on the `tar` tool). This is **not** a Docker image archive containing `CMD`, `ENTRYPOINT`, config metadata, and layers for `docker load`.

Distinguish:

- `type=local`: writes output as a **directory**.
- `type=tar`: writes output as a **filesystem tarball**.
- Neither automatically creates an image archive understood by Docker Engine.

If the goal is transporting a runnable image, use `type=docker` or `type=oci` matching your target importer rather than `type=tar` expecting `docker load` to accept it.

## 9. Exporting Docker Image Archives and OCI Image Layouts

Sometimes pipelines must transport images across air-gapped environments, inspect them offline, or store them as CI artifacts. Two exporters emit **image formats**, distinct from rootfs tarballs.

### 9.1. Docker Image Archive: `type=docker,dest=...`

```bash
docker buildx build \
  --platform linux/amd64 \
  -t demo/buildx-export:archive \
  --output=type=docker,dest=./docker-image.tar \
  .

docker load -i ./docker-image.tar
docker image inspect demo/buildx-export:archive \
  --format 'ImageID={{.Id}}'
```

Here, `dest` instructs the exporter to **write the image archive to a file** rather than loading it directly via `--load`. After `docker load -i`, Docker Engine registers the image and can run it with its configured metadata if the archive is compatible.

A Docker image archive is not a `type=tar` rootfs tarball. On engines using the classic image store, loading **multi-platform** archives via the Docker exporter has limitations; this example picks a single platform for safety and predictability.

### 9.2. OCI Image Layout: `type=oci,dest=...`

```bash
docker buildx build \
  --platform linux/amd64 \
  -t demo/buildx-export:oci \
  --output=type=oci,dest=./image.oci.tar \
  .

tar -tf ./image.oci.tar
```

An OCI image layout archive typically contains entries such as:

```text
oci-layout
index.json
blobs/sha256/...
```

This follows the OCI layout with manifests/indexes, configs, and content-addressed blobs. Do not assume `docker load` across **every Docker Engine/image store version** can directly import OCI layout tarballs. Use an OCI-compatible importer/converter when ingesting or inspecting, and verify the artifact's format and manifests.

### 9.3. Comparing the Four Filesystem-Written Outputs

| Exporter | Output contents | Contains runnable image metadata? | How to inspect |
|---|---|---|---|
| `type=local` | Directory tree / root filesystem under `dest` | Not in image format | List and read files in the directory |
| `type=tar` | Tarball of root filesystem | Not in image format | `tar -tf`, controlled extraction |
| `type=docker,dest=...` | Docker-format image archive | Yes | `docker load`, `docker image inspect` |
| `type=oci,dest=...` | OCI image layout inside a tar | Yes | Inspect `oci-layout`/`index.json`, use OCI-aware importer |

## 10. Multi-Platform: Decide the Export Strategy Before Building

Buildx can build multiple platforms in one command:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/buildx-export:multi \
  --push \
  .
```

This is the standard pattern for publishing an **image index/manifest list** to a registry. Building for multiple platforms does not imply:

- Every local Docker image store can load all variants.
- Root filesystem exporters automatically merge multiple OS/architectures into one runnable file tree.
- OCI/Docker tarballs or registry manifests look identical across exporter settings.

When exporting file trees across multiple platforms, separate destinations or inspect platform subdirectory behavior. When exporting multi-platform images, ensure suitable builders, base images, and runtime tooling, and inspect each per-architecture manifest inside the registry or OCI layout.

For compiled applications, even with the same Dockerfile, `linux/amd64` and `linux/arm64` produce different binaries. The **index digest** and **individual platform manifest digests** are distinct objects; when pinning images in deployment environments, know which level you are pinning.

## 11. Cache Export Is Different from Artifact Export

BuildKit has dedicated flags for **caching**:

```bash
# Local cache syntax example; does not create a runnable image in ./build-cache.
docker buildx build \
  --cache-to=type=local,dest=./build-cache \
  -t demo/buildx-export:cache-test \
  --load \
  .

# Reuse local cache on the next build.
docker buildx build \
  --cache-from=type=local,src=./build-cache \
  -t demo/buildx-export:cache-test2 \
  --load \
  .
```

`--cache-to=type=local,dest=...` stores **build cache** for future builds, unlike `--output=type=local,dest=...` which exports the resulting filesystem. Both directories have completely different structures and purposes.

Similarly, cache can be exported to a registry in CI when supported by the builder:

```bash
docker buildx build \
  --cache-to=type=registry,ref=registry.example.com/team/build-cache:main,mode=max \
  --cache-from=type=registry,ref=registry.example.com/team/build-cache:main \
  -t registry.example.com/team/buildx-export:1 \
  --push \
  .
```

Here the **cache ref** accelerates future builds, while the **image ref** is the deployable artifact. Avoid sharing the same ref between cache and release images unless managed explicitly, as they have separate formats and lifecycles.

Caches can store metadata and build contents that require protection. BuildKit secret mounts keep secret values out of layers by default, yet if a `RUN` command deliberately writes a secret into the filesystem, logs, or artifacts, exporting caches or images can expose it. Securing registry cache ACLs is just as important as securing image repositories.

## 12. Verifying Outputs and Build Traceability

CI/CD pipelines should verify the **actual export destination**, not merely that `docker buildx build` exited with code 0.

| After export type | Evidence to collect | Do not assume |
|---|---|---|
| `--load` | `docker image inspect`, smoke test with `docker run` | Do not assume image was pushed to registry |
| `--push` | Registry manifest/index, published digest, pull test per platform | Do not assume image was loaded into local daemon |
| `type=local` | Filenames, contents, artifact hashes/checksums | Do not treat directory as an image archive |
| `type=tar` | File listing / tar checksum | Do not pass to `docker load` if it is only a rootfs tar |
| `type=docker` | Archive verification, `docker load` in target environment | Do not assume multi-platform load is always supported |
| `type=oci` | OCI layout/index, manifest and digest, compatible importer | Do not assume every Docker importer reads it directly |
| `--cache-to` | Cache exists and `--cache-from` reuses it | Do not treat cache ref as a deployable image |

### 12.1. Recording Build Metadata

Buildx can emit result metadata via `--metadata-file`:

```bash
docker buildx build \
  --platform linux/amd64 \
  --metadata-file ./build-metadata.json \
  --load -t demo/buildx-export:metadata .
```

Depending on Buildx version, exporter, and configuration, the JSON metadata may include digests and additional fields. Always **inspect the fields actually emitted**, rather than assuming a local-only export yields a registry manifest digest.

For supply-chain verification, combine source commit, Dockerfile/build args, base image digest, platform, builder version, SBOM, provenance/attestations, and the released artifact digest. Enabling attestations or changing export settings can alter the registry image index/digest; account for this when comparing builds.

### 12.2. Guidelines for Verifying Exported Files

For distributable file artifacts, compute checksums directly on the **actual exported file** rather than inferring from logs:

```bash
sha256sum ./artifact-rootfs.tar
sha256sum ./docker-image.tar
sha256sum ./image.oci.tar
```

`sha256sum` is standard on POSIX systems; on PowerShell use `Get-FileHash`. An archive hash depends on the exact archive bytes produced, including metadata, formatting, and exporter behavior; matching hashes compare **archives**, not whether internal binaries satisfy security requirements.

## 13. Common Errors and Resolutions

| Symptom | Possible cause | Verification / fix |
|---|---|---|
| Build succeeds yet `docker image ls` shows no image | `docker-container` builder had no Engine-loading output | Check `docker buildx ls`; build with `--load` or pull pushed image |
| Buildx warns no output was specified | Builder does not auto-load; result stays in build cache | Specify `--load`, `--push`, or `--output` for your goal |
| Multi-platform `--load` fails | Image store/exporter lacks multi-platform load support | Use single platform locally, containerd image store, or `--push` to registry |
| `--push` fails with unauthorized/denied | Not logged in, wrong repository, insufficient token scope | Verify registry hostname, `docker login`, and permissions |
| `--push` fails due to platform | Builder cannot execute target, lacks runtime/emulation, or base lacks platform | `docker buildx inspect --bootstrap`; check `imagetools inspect`, builder nodes |
| `--output=type=local` writes huge OS file tree | Exported stage includes full base image filesystem | Add `FROM scratch AS artifact` stage and export `--target artifact` |
| Output directory bloats cache/context | Destination sits inside build context and `COPY . .` reads it | Move `dest` outside context or add to `.dockerignore` |
| `docker load -i rootfs.tar` fails | `type=tar` is filesystem tar without Docker image metadata | Use `type=docker,dest=...` to produce a Docker archive |
| `docker load` rejects OCI archive | Importer/image store lacks support for that format | Use OCI-aware tooling or Docker exporter as appropriate |
| Tag pulls cleanly yet wrong architecture runs | Manifest/platform mismatch with target host | Check index and `--platform`, pin proper digest |
| `docker run` cannot find image after `--push` | Push does not auto-load into local Engine | `docker pull` from registry or build separately with `--load` |
| `docker images` shows stale tag | CLI connected to another daemon/context or didn't overwrite there | Check `docker context show`, builder, `image inspect`, digest |
| Different digest from identical Dockerfile | Different platform, base image, metadata, compression, attestation, or timestamps | Compare inputs, output format, layers/config, and provenance |

### 13.1. Priority Diagnostic Commands

```bash
docker context show
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
docker image ls
docker system df -v
```

If the issue is registry-side, continue with `docker buildx imagetools inspect REF`; if file-export-side, inspect file type and layout; if local-Engine-side, run `docker image inspect` and test a container on the exact daemon.

## 14. Choosing Exporters in DevOps Workflows

A real workflow often uses different exporters across stages:

```mermaid
flowchart LR
    A["Developer build"] --> B["--load"]
    B --> C["Smoke test with docker run"]
    C --> D["Multi-platform CI build"]
    D --> E["--push to registry"]
    D --> F["type=local: artifacts/coverage"]
    E --> G["Deploy via verified digest"]
    F --> H["Store CI artifact"]
```

- **Local development:** prefer `--load` for quick container tests; pick a single platform matching your machine.
- **Release pipelines:** use `--push` to an access-controlled registry, verify manifests/digests, sign/attest per policy, and deploy by digest.
- **Static artifact builds:** use `--target artifact --output=type=local,dest=...` or `type=tar` to extract files without bundling an unnecessary runtime image.
- **Offline handoff:** pick `type=docker` or `type=oci` matching the target importer and retention policy; verify checksums and compatibility.
- **Speed optimization:** configure caching separately; never mix cache output with image/artifact output.

With Docker Compose, `docker compose build` and `docker compose up` target building images to run services on the associated Docker Engine; that differs from Buildx workflows exporting `type=local` artifacts or multi-platform registry image indexes. For pipelines with multiple export targets, invoke explicit `docker buildx build` commands stating the exact exporter rather than assuming Compose will save artifacts where CI expects.

## 15. Self-Check Questions

1. Why can `docker buildx build -t demo/app:1 .` report success while `docker image ls` shows no tag?
2. How do `--load` and `--push` differ in storage destination and verification?
3. When does `--target artifact --output=type=local,dest=./out` make more sense than exporting a Docker image?
4. Why is `type=tar` not equivalent to `type=docker,dest=image.tar`?
5. What fundamental files/paths exist in an OCI image layout? Why can `docker load` not always import it?
6. During multi-platform builds, when does `--load` hit limitations? What is the standard alternative distribution path?
7. How does `--cache-to=type=local,dest=...` differ from `--output=type=local,dest=...`?
8. Why is an image pushed to a registry not appearing in the local image store expected behavior?
9. When measuring reproducibility, must image config, layer, and manifest/index digests all match?
10. Why should Buildx output directories sit outside the build context or inside `.dockerignore`?
11. What unwanted files might exporting `type=local` of a `runtime` stage include?
12. Before deploying an image from a registry, what must be verified beyond `--push` exiting 0?

### Comparison Hints

- **Questions 1–2:** Driver/exporter governs destination; `--load` targets Docker Engine's image store, `--push` targets a registry.
- **Questions 3–5:** `local`/`tar` are root filesystems; `docker`/`oci` carry image metadata. Importer compatibility must be verified.
- **Questions 6–8:** Classic local stores restrict multi-platform loading; registries are standard for image indexes. Cache export differs from image output.
- **Questions 9–10:** Configs, filesystem layers, and manifests/indexes are distinct objects; outputs inside context can bust cache and cause bloat.
- **Questions 11–12:** Exporting a runtime stage's rootfs carries the entire base OS filesystem; releases require verifying digest, platform, registry ACLs, and provenance.

**Concluding principle:** BuildKit determines how results are built, while **the exporter determines where results go and in what format**. Selecting the right `--load`, `--push`, `type=local`, `type=tar`, `type=docker`, or `type=oci` and verifying at that exact destination turns Docker builds into testable, distributable, and traceable deployment artifacts.
