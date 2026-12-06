# Combining Multiple Image Variants Under a Single Published Reference

## 1. The Problem: One Image Name, Multiple Execution Platforms

In a Docker ecosystem, deployment hosts do not necessarily share the same CPU architecture. One server or runner may run **Linux/AMD64**, while an ARM64 machine or edge device runs **Linux/ARM64**. If you build only an AMD64-binary image and push that same tag to an ARM64 machine, the container may fail with `exec format error` or the registry will fail to provide a matching variant.

Engineering teams do not want to force every user to remember separate tags like `myapp:amd64` and `myapp:arm64`. Instead, the Docker/OCI ecosystem lets **a single published reference** (e.g., `registry.example.com/team/myapp:1.0`) point to a **manifest list or image index**, underneath containing images built for each platform. Docker Engine and the runtime select the matching variant on pull/run based on operating system, architecture, and supported platform criteria.

This lesson belongs to the **Multi-Platform Builds** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module. This knowledge connects Docker Engine, images, Dockerfiles, BuildKit, Buildx, registries, Compose, resource controls, and supply chain security to release applications consistently across environments.

After studying this lesson, you will be able to:

- Distinguish **image manifest**, **OCI image index**, **Docker manifest list**, **repository/tag**, and **digest**.
- Explain how a single tag can represent multiple `os/architecture[/variant]` variants while each variant maintains its own compatible filesystem/binary.
- Build and push a multi-platform image using `docker buildx build --platform ... --push`.
- Merge separately built images into a single index using `docker buildx imagetools create` when appropriate.
- Inspect published platforms with `docker buildx imagetools inspect`, comparing the index digest against per-platform manifest digests.
- Understand `docker pull`/`docker run` behavior, platform selection, emulation, local image store limits, and practical testing.
- Design secure CI workflows: separating build/test, assembling images, verifying digests, signatures, SBOM/provenance, and registry permissions.
- Diagnose `no matching manifest`, wrong-architecture errors, overwritten tags, missing variants, or index push failures.

## 2. Data Model: Image Manifest and Image Index

An **image manifest** typically describes one specific image variant: it references an **image configuration** and **filesystem layers**. The image configuration holds runtime details such as entrypoint/command, environment, labels, and related attributes, while layers hold the packaged filesystem.

An OCI **image index** (or Docker-format **manifest list**) is a higher-level document listing multiple descriptors pointing to child manifests or related descriptors. For multi-platform images, image manifest descriptors carry platform metadata so clients select the right variant.

```mermaid
flowchart TB
    TAG["registry.example.com/team/api:1.0"] --> INDEX["OCI image index / Docker manifest list"]
    INDEX --> AMD["Image manifest: linux/amd64"]
    INDEX --> ARM["Image manifest: linux/arm64"]
    AMD --> CONFAMD["AMD64 Image config"]
    AMD --> LAYAMD["AMD64 Filesystem layers"]
    ARM --> CONFARM["ARM64 Image config"]
    ARM --> LAYARM["ARM64 Filesystem layers"]
    INDEX -.-> ATTEST["Additional descriptor: provenance/SBOM, if present"]
```

**Points not to confuse:**

- `registry.example.com/team/api:1.0` is a **reference name** used by consumers; this name does not directly cram two binaries into one single filesystem.
- An index contains **digest references** to child manifests, not simply an arbitrary list of URLs.
- Separate AMD64 and ARM64 manifests can reference different layers; shared data may still be deduplicated by the registry by digest if contents are identical.
- When selecting ARM64, the client uses the ARM64 manifest and its referenced layers/config. Docker does not magically turn an AMD64 binary into an ARM64 binary just because an index exists.
- Another reference may point directly to a **single-platform manifest** instead of an image index. Not every image is multi-platform.

### 2.1 Comparing Four Concepts

| Concept | Subject | Purpose | Easy to Confuse |
| --- | --- | --- | --- |
| **Tag** | A name like `team/api:1.0` in a repository | Convenient pointer for publishing/pulling | A tag can be updated to point to a different digest |
| **Index / manifest list** | Top-level document containing descriptors | Publishes multiple variants under **one reference** | Not a merged image filesystem |
| **Variant manifest** | Describes config/layers for a given image | Specifies data to pull for a matching platform | Not the entire index |
| **Digest** | Content hash of a referenced document/object | Content-addressable ID supporting version control | The **index** digest differs from a **child manifest** digest |

A tag is merely a registry pointer. **Changing a tag** does not fix a binary built for the wrong architecture. **Pinning the index digest** locks the exact descriptors/metadata of the index; to ship a patch for one variant, update the artifact, create a new index, and publish a new digest.

### 2.2 OCI Image Index and Docker Manifest List

In practice, you may encounter two media types equivalent in variant-selection purpose:

- `application/vnd.oci.image.index.v1+json`: **OCI image index**.
- `application/vnd.docker.distribution.manifest.list.v2+json`: **Docker manifest list**.

Modern tools and registries usually support both, but when integrating with older registries, caching proxies, scanners, or specialized deployment tools, verify specific media type support. Do not assume a command succeeding against registry A is guaranteed compatible with registry B.

With OCI, an index can also include descriptors for artifacts/attestations depending on the workflow. When parsing output, do not assume every descriptor represents a runnable variant.

## 3. Platform Is a Set of Attributes, Not Just a CPU Name

A **platform** is typically expressed as:

```text
<os>/<architecture>[/<variant>]
linux/amd64
linux/arm64
linux/arm/v7
windows/amd64
```

Where:

- **OS:** required operating system environment, e.g., Linux or Windows.
- **Architecture:** CPU architecture, e.g., `amd64` or `arm64`.
- **Variant:** sub-variant when distinguishing specific capabilities/ABI; commonly `arm/v7`.
- Additional metadata fields may matter for Windows images, such as OS version or features supported by the runtime/registry.

`amd64` is the Docker/Go ecosystem architecture name for the x86-64 family; `arm64` corresponds to AArch64. Neither name refers to a specific Linux distribution.

### 3.1 Builder Platform vs. Output Image Platform

In BuildKit, distinguish:

| Term | Question Answered | Example |
| --- | --- | --- |
| `BUILDPLATFORM` | On which platform does the build execute? | Builder runs `linux/amd64` |
| `TARGETPLATFORM` | For which platform is the image created? | Targeting `linux/arm64` |
| `TARGETOS` | What is the target operating system? | `linux` |
| `TARGETARCH` | What is the target architecture? | `arm64` |
| `TARGETVARIANT` | Is there a specific target variant? | `v7` when using `linux/arm/v7` |

Note: A Dockerfile can use BuildKit's automatic variables in `FROM --platform=...`. To use `TARGETOS`/`TARGETARCH` inside a stage, typically redeclare `ARG TARGETOS`/`ARG TARGETARCH` inside that stage.

### 3.2 Why Doesn't an Index Solve Cross-Compilation?

An index is a **distribution structure**. It lets one reference point to **already properly built** per-platform artifacts. To produce those artifacts, the builder needs one of these strategies:

1. Run builds on **native hosts/runners** for each architecture.
2. Use **emulation** such as QEMU/binfmt when the environment allows, accepting its cost and limitations.
3. Use toolchain **cross-compilation**, controlling OS/arch/ABI and runtime dependencies.

If both child manifests accidentally contain an AMD64 binary, an index labeled `linux/arm64` still will not make the ARM64 variant run. Never treat `imagetools create` as a converter or recompiler.

## 4. How Does a Registry Select a Variant?

When a user requests a multi-platform reference, the Docker Engine/registry client broadly follows this flow:

```mermaid
flowchart TD
    REQ["docker pull team/api:1.0"] --> REF["Resolve tag to index/manifest"]
    REF --> Q{"Does reference have multiple platforms?"}
    Q -->|"Yes"| PLATFORM["Determine requested or daemon-default platform"]
    PLATFORM --> MATCH{"Matching manifest exists?"}
    MATCH -->|"Yes"| IMG["Fetch variant's image config and layers"]
    MATCH -->|"No"| ERR["Error: no matching manifest / unsupported platform"]
    Q -->|"No"| SINGLE["Read single-platform manifest"]
    SINGLE --> COMPAT{"Compatible with host/runtime?"}
    COMPAT -->|"Yes"| IMG
    COMPAT -->|"No"| ERR
    IMG --> RUN["Create container and run application"]
```

Most common Linux environments automatically pick the variant matching the Docker Engine's OS/architecture. You can explicitly request a platform with `--platform` where supported.

**Important:** a successful `docker pull` or matching manifest **is not enough to prove the application starts cleanly**. A container can still fail due to a wrong binary, missing dynamic loader, native libraries, bad app config, or CPU feature incompatibility.

### 4.1 Difference Between Metadata and Runnability

For example:

- An index advertises `linux/arm64`: this shows the publisher declared a corresponding variant.
- The ARM64 manifest pulls cleanly: the registry delivers the expected contents.
- The ARM64 container starts cleanly: the binary and runtime dependencies are compatible enough to run.
- Unit/integration tests pass on ARM64: deeper proof about the application in the target environment.

These four levels **are not equivalent**. For critical releases, verify both manifests/index and run smoke/integration tests.

## 5. Publishing Multi-Platform with Buildx in One Command

The most common approach uses Buildx to create variants and publish an index under one tag:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.0 \
  --push \
  --progress=plain \
  .
```

This is **illustrative syntax**. Replace registry/repository/tag with a real, authorized destination before running. The command pushes images to a registry and creates or updates the published tag, so only run it in test projects or approved pipelines.

Explanation:

- `--platform linux/amd64,linux/arm64` requests two variants from the same Dockerfile/build context.
- `--tag ...:1.0` sets **one published reference** for the aggregated output.
- `--push` sends manifests/layers and the appropriate index to the registry.
- `--progress=plain` prints each BuildKit step, useful for inspecting per-stage architecture, cache, emulation, or errors.
- `.` is the build context; if Dockerfile/source are unsuitable for multiple architectures, the build can still fail.

### 5.1 Prerequisites Before Building

1. **Working Docker Engine/Buildx:** verify `docker version` and `docker buildx version`.
2. **Multi-platform capable builder:** run `docker buildx ls` and `docker buildx inspect --bootstrap` to inspect drivers and available platforms.
3. **Execution strategy in place:** native runners, cross-compilation, or suitable emulation.
4. **Base images provide matching variants:** `FROM` references must have base images for target platforms or be handled via valid cross-platform logic.
5. **Registry authenticated:** account has push permissions and the repo exists or creation is permitted.
6. **Consistent build context/lockfiles:** controlled identical source; do not mix sources across platforms.
7. **Permissions and security:** restrict secrets and avoid pushing experiments to production tags.

### 5.2 Choosing the Right Builder

```bash
docker buildx ls
docker buildx inspect --bootstrap
```

Buildx supports multiple drivers. The `docker` driver uses the current Docker Engine's build capability, while `docker-container` runs BuildKit inside a separate container, often useful for multi-platform setups and external caches. Multi-architecture build and image export support depends on the **driver, image store, Docker Engine, and machine setup**.

A common test setup when a dedicated builder is needed:

```bash
docker buildx create --name multi-lab-006 --driver docker-container --use
docker buildx inspect --bootstrap
```

The builder creation command illustrates a test environment only; it creates a builder container, consumes resources, and switches the active builder. Do not create or switch builders on a shared Engine without understanding the impact on other jobs. A `docker-container` builder does not automatically load multi-architecture outputs into the local Docker Engine image store without appropriate export configuration.

### 5.3 `--push` and `--load` Are Not the Same

| Output | Typically Used For | Limitations to Remember |
| --- | --- | --- |
| `--push` | Publishing images/index to a registry | Requires registry permissions and network; updates tag at destination |
| `--load` | Loading output into local Docker Engine image store | Support for storing a **multi-platform index** depends on image store and builder; many classic stores only load a single platform |
| `--output=type=oci,dest=...` | Exporting an OCI artifact per builder capabilities | Requires tools to inspect/handle OCI archives/manifests; does not equal publishing |
| Build without output on certain drivers | Keeps result in builder cache or driver-dependent behavior | Do not assume the image will appear in `docker images` or a registry |

To publish a shared reference on a registry, **`--push` is usually the clearest path**. Do not conclude a multi-platform build failed just because local `docker images` does not show a manifest list after building: the image store may differ or output was not loaded.

## 6. Writing a Dockerfile Properly for Multiple Platforms

Consider a Go project with `go.mod`, `go.sum`, and program code at `./cmd/server`. Provided the code supports `CGO_ENABLED=0`, we can run the compiler on the builder's architecture and compile for the target.

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
WORKDIR /src

ARG TARGETOS
ARG TARGETARCH

COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=build --chown=65532:65532 /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

**Why this pattern works across multiple platforms:**

- The build stage uses `--platform=$BUILDPLATFORM`: the Go toolchain runs on the builder's architecture, avoiding forcing the compiler through emulation unnecessarily.
- `TARGETOS`/`TARGETARCH` are supplied by BuildKit and declared in the stage so `go build` emits the right target binary.
- The runtime stage **does not hardcode `--platform=linux/amd64`**: the builder picks the distroless base variant matching the requested target platform.
- Final output contains different binaries for AMD64 and ARM64. Buildx can publish those images in the same index when building both targets.
- Runtime runs non-root and carries no compiler/source. Never place a differently built binary into a manifest and just edit metadata labels.

**Limitations:** if the project uses CGO, C/C++ libraries, native plugins, or architecture-specific code, separate target toolchains and runtimes are required. Tests running only on `BUILDPLATFORM` do not replace smoke tests on `TARGETPLATFORM` machines.

### 6.1 Avoid Forcing Platforms with Fixed Values

Do not accidentally write:

```dockerfile
FROM --platform=linux/amd64 golang:1.25-bookworm AS build
```

across every stage if your goal is supporting ARM64. Such pinning can force unintended emulation/architectures, trigger BuildKit warnings, or produce incompatible artifacts. Use automatic platform variables when needed and verify each stage receives the right inputs.

### 6.2 Multi-Platform `FROM` Yet Wrong Output

A base image supporting both AMD64/ARM64 does not prove your program was compiled properly. For example, `COPY ./prebuilt/server /server` could copy an AMD64 binary from a developer laptop into both variants. Buildx can still generate an index with two manifests, yet the ARM64 runtime will fail to execute. Ensure binary compilation/copying branches by target OS/arch or runs separately on native runners.

## 7. One Published Reference from Separately Built Images

Not every pipeline can build both architectures in the same builder. Some setups use native AMD64 and ARM64 runners, build/push **two separate images**, and then merge the manifests into a unified index.

### 7.1 Step A — Build and Push Both Variants

On the AMD64 runner, from the same verified source/commit:

```bash
docker buildx build \
  --platform linux/amd64 \
  --tag registry.example.com/team/api:1.0-amd64 \
  --push .
```

On the ARM64 runner:

```bash
docker buildx build \
  --platform linux/arm64 \
  --tag registry.example.com/team/api:1.0-arm64 \
  --push .
```

**The `:1.0-amd64` and `:1.0-arm64` tags are intermediate tags**, not meant to force end users to choose manually. Both jobs must use **the same source revision, dependency lockfile, base image policy, and build info**; otherwise you are merely merging two different-version artifacts under one tag.

Separate builds also bring synchronization requirements for tests/scans/supply chain: never merge a tested variant with an untested variant.

### 7.2 Step B — Merge the Index/Manifest List in the Registry

Once both variants are pushed and verified:

```bash
docker buildx imagetools create \
  --tag registry.example.com/team/api:1.0 \
  registry.example.com/team/api:1.0-amd64 \
  registry.example.com/team/api:1.0-arm64
```

`docker buildx imagetools create` operates on image references in the registry, creating or publishing an index containing the specified sources as supported by the tool. It **does not recompile code** and does not alter the CPU architecture of binaries.

This operation requires write permission on the target tag, read permission on sources, and a registry supporting the corresponding media types/manifests. When sources are single-platform manifests, creating the index aggregates the appropriate descriptors; if a source is already a multi-platform index or includes attestations, inspect the specific output rather than guessing descriptor counts.

After creation, end users pull `registry.example.com/team/api:1.0`. Variant selection becomes the client/runtime's responsibility by platform, removing the need for architecture-suffixed tags in standard usage.

### 7.3 Preferring Digests Over Intermediate Tags

Intermediate tags can be overwritten between build time and merge time. In strict CI, store **each manifest/output digest** after pushing and build the index from **digest-pinned references** (where registry syntax allows), rather than relying on mutable tags.

Each job should report: commit, target platform, digest, test pass/fail, and provenance. The merge job should only run once all verified results arrive. The final index digest should also be recorded so deployment stages reference the exact released artifact.

### 7.4 Comparing Both Publishing Strategies

| Approach | Pros | Risks / Conditions |
| --- | --- | --- |
| **Single multi-platform Buildx command** | Simple; one Dockerfile/source and push command creates index | Builder must be able to produce every platform; emulation can be slow |
| **Multiple native runners + imagetools create** | Leverages native hardware, tests per platform, and merges to one tag | Must synchronize commit/digests, gate on job failure, manage manifest merge permissions |
| **Publishing two separate tags without an index** | Easy if serving only preconfigured hosts | Users and deployments must pick tags manually; easy to choose wrong architecture |

**Selection:** if multi-platform Buildx on a single builder meets speed and correctness goals, the first approach is usually simpler to maintain. If parallel native builds in CI are faster and require separate per-CPU testing, the second approach fits well given clear aggregation/gating jobs.

## 8. Verifying a Published Index

### 8.1 Inspecting via the Registry

```bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
```

Illustrative example output, **not actual logs**:

```text
Name:      registry.example.com/team/api:1.0
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:<index-digest>

Manifests:
  Name:     registry.example.com/team/api@sha256:<amd64-manifest-digest>
  Platform: linux/amd64
  Name:     registry.example.com/team/api@sha256:<arm64-manifest-digest>
  Platform: linux/arm64
```

Strings `<index-digest>`, `<amd64-manifest-digest>`, and `<arm64-manifest-digest>` are **placeholders** to distinguish reference levels, not valid pullable digests. Actual output format varies by Buildx version and OCI/Docker media type.

Things to verify:

1. Target tag resolves from the registry.
2. Root descriptor is an **image index / manifest list** rather than a single manifest (when multiple platforms are required).
3. List includes **`linux/amd64`** and **`linux/arm64`** with accurate platforms.
4. Each entry has a manifest digest accessible in the registry.
5. Index digest is recorded in release records; if the tag changes, the new reference can be detected.
6. Extra entries like attestations are properly understood and not treated as runtime images.

### 8.2 Viewing Raw JSON

```bash
docker buildx imagetools inspect --raw registry.example.com/team/api:1.0
```

Output may be an OCI index or Docker manifest list containing `schemaVersion`, `mediaType`, and a `manifests` array. For an OCI index, a condensed example:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "size": 1200,
      "platform": { "os": "linux", "architecture": "amd64" }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "size": 1200,
      "platform": { "os": "linux", "architecture": "arm64" }
    }
  ]
}
```

This is **illustrative JSON** with fake digests and example sizes. Beyond these fields, descriptors may include `annotations`, `urls`, or other metadata depending on format and purpose.

**Distinction to keep in mind:** the **index** digest is not an item inside the array as a separate `platform`; it is the hash of the index document itself. Each `manifests[]` digest points to a child manifest. Replacing one child manifest with a new digest alters the index, giving it a new digest.

### 8.3 Format, Verification, and Security

An index containing two matching platform lines is not proof of a secure application. Combine with:

- Checking whether base images are maintained and runtime packages are vulnerability-scanned.
- Verifying **provenance/attestation/SBOM** per release policy.
- Matching pushed digests to artifacts built and tested from approved commits.
- Pulling and running containers on representative machines for each architecture.
- Checking signatures tied to the **index digest** and/or manifest digests according to the active signing model.

An index may contain manifests/descriptors for **attestations** displaying `unknown/unknown` in certain tools and BuildKit versions. Do not jump to concluding a CPU variant is broken, nor blindly assume every unknown entry is a valid attestation; inspect media type, annotations, and metadata.

## 9. Pulling and Running Automatically Selected Images

Once an index is published to the registry:

```bash
docker pull registry.example.com/team/api:1.0
docker run --rm registry.example.com/team/api:1.0 --help
```

`docker run ... --help` is an example **only if the real application supports `--help` and exits cleanly**. Not every image can be run with this argument; use the appropriate healthcheck/smoke-test command to verify the actual application.

Docker typically selects the variant matching the daemon's platform. To test a specific variant:

```bash
docker pull --platform linux/arm64 registry.example.com/team/api:1.0
docker run --rm --platform linux/arm64 registry.example.com/team/api:1.0 --help
```

Effects of `--platform`:

- Requests fetching/running that platform **if the image contains that variant**.
- Does not guarantee the host can execute a different-architecture binary; may require emulation or a native host.
- Does not alter the index on the registry.
- In some image store setups, holding multiple platforms locally under the same tag has varying limitations; when certainty is needed, use an index-supporting image store or work explicitly with platforms/digests.

With Compose, a specific platform can be declared on a service when a deployment environment requires it, though normally **hardcoding is unnecessary** if the image is multi-platform and you want clients to select their native platform automatically:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    ports:
      - "127.0.0.1:8080:8080"
```

This Compose snippet merely illustrates referencing **one shared tag**. It does not guarantee the app listens on port 8080 or that the placeholder registry exists. To force a platform (e.g., for testing), Compose has `platform: linux/arm64`, subject to host execution capability.

## 10. Hands-On A: Creating an Index from One Dockerfile

**Goal:** build a Linux/AMD64 and Linux/ARM64 image from the same source and publish a single shared tag. Use a test registry where you have push permissions; examples use placeholder namespaces—**do not run verbatim**.

### 10.1 Prepare Minimal Go Code

Create a dedicated lab directory containing `go.mod`, `main.go`, and `Dockerfile`.

`go.mod`:

```go
module example.com/multi-platform-lab

go 1.25.0
```

`main.go`:

```go
package main

import (
    "fmt"
    "runtime"
)

func main() {
    fmt.Printf("hello from %s/%s\n", runtime.GOOS, runtime.GOARCH)
}
```

This is pure Go using no external libraries; a `go.sum` file may not exist in this lab. Thus, the Dockerfile below only `COPY`s `go.mod` and source without requiring `go.sum`.

### 10.2 Multi-Platform Dockerfile

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
WORKDIR /src

ARG TARGETOS
ARG TARGETARCH

COPY go.mod ./
COPY main.go ./
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/app ./main.go

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build --chown=65532:65532 /out/app /app
USER 65532:65532
ENTRYPOINT ["/app"]
```

The build stage runs on `BUILDPLATFORM` while emitting binaries per `TARGETOS`/`TARGETARCH`. The runtime stage picks the distroless image matching the target platform. Before production use, verify platform support, source digests, and base image patches.

### 10.3 Check Builder and Publish

```bash
docker context show
docker buildx ls
docker buildx inspect --bootstrap
```

Select a builder capable of producing both variants. If unsupported, prepare a custom builder, multi-node build, or appropriate emulation according to environment permissions.

After setting a tag in a real test registry:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --progress=plain \
  --push \
  -t registry.example.com/lab/multi-platform-006:1.0 .
```

This command requires push permissions. When run successfully on a suitable builder and registry, output is typically an index/manifest list containing both variants. With the Go app above, each variant prints its own binary's platform on startup.

### 10.4 Read the Index and Record Digests

```bash
docker buildx imagetools inspect registry.example.com/lab/multi-platform-006:1.0
docker buildx imagetools inspect --raw registry.example.com/lab/multi-platform-006:1.0
```

Record the index digest and both manifest digests. If one platform is missing, do not consider the release passing. Investigate build errors, requested platform names, pushed tag, and whether the registry actually stored the index.

### 10.5 Verify Execution on Each Host

On a native Linux/AMD64 host:

```bash
docker run --rm registry.example.com/lab/multi-platform-006:1.0
```

Expected output of the example program:

```text
hello from linux/amd64
```

On a native Linux/ARM64 host:

```bash
docker run --rm registry.example.com/lab/multi-platform-006:1.0
```

Expected:

```text
hello from linux/arm64
```

These are **expected outputs for the sample code** when both native machines have daemons with registry access and the image runs cleanly. Do not claim live execution without actual logs from the learner. If only an AMD64 machine is available, you can test `--platform linux/arm64` when emulation is configured, but that check **does not replace** testing on a real ARM64 host.

### 10.6 Acceptance Criteria Table

| Condition | Result to Verify |
| --- | --- |
| Identical `go.mod` and `main.go` for both platforms | Source revision is fixed in CI |
| Buildx build succeeds | Both variants have valid manifests/outputs |
| Registry tag `:1.0` exists | Tag resolves to an index, not a single manifest |
| `imagetools inspect` | Lists `linux/amd64` and `linux/arm64` |
| Run on AMD64 host | Program prints `linux/amd64` |
| Run on ARM64 host | Program prints `linux/arm64` |
| Release record | Index digest and test/provenance info stored |

## 11. Hands-On B: Merging Variants Built by Two Separate Runners

Suppose an organization has AMD64 and ARM64 runners. Two jobs were tested independently and pushed two intermediate tags `api:1.0-amd64` and `api:1.0-arm64` from the same commit. The aggregation job will:

### Step 1 — Inspect Each Source

```bash
docker buildx imagetools inspect registry.example.com/team/api:1.0-amd64
docker buildx imagetools inspect registry.example.com/team/api:1.0-arm64
```

Verify each tag references the exact platform built. If the ARM64 image reports as AMD64 or a source unexpectedly contains multiple platforms, do not proceed with merging.

### Step 2 — Merge Into One Reference

```bash
docker buildx imagetools create \
  -t registry.example.com/team/api:1.0 \
  registry.example.com/team/api:1.0-amd64 \
  registry.example.com/team/api:1.0-arm64
```

The output tag is the single published endpoint. Do not run this job if any variant has not passed test/scan gates or source digests are unconfirmed.

### Step 3 — Re-Verify the Target Index

```bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
```

Capture the **final index digest** into the release record. If either platform is missing, fail the job rather than "publishing temporarily" and hoping clients compensate. Distinguish whether `:1.0` currently references the new index or was overwritten by another job with a single-platform manifest.

### Step 4 — Tag Overwrite Scenario

Suppose the AMD64 job writes `api:1.0` first, and then the ARM64 job also writes `api:1.0`. If each job pushes a single-platform image directly to **the same tag**, the later job makes the tag point to a different manifest, dropping the earlier platform from that tag. **Pushing the same tag from two machines does not make the registry merge them automatically.**

Solution: use separate per-platform intermediate tags/digests, followed by **one single aggregation job** that creates the index and holds permission to update the published tag. This is one of the most critical CI failure modes for multi-platform releases.

## 12. Digests, Image Signing, and Avoiding Tag Drift

### 12.1 Three Levels of Identity

Suppose you have:

```text
registry.example.com/team/api:1.0
  -> index digest D_index
      -> linux/amd64 manifest digest D_amd64
      -> linux/arm64 manifest digest D_arm64
```

Values `D_index`, `D_amd64`, and `D_arm64` are **different**, because they hash different documents. When updating only the ARM64 variant:

- The ARM64 manifest can receive a new digest.
- The index changes because the ARM64 descriptor changed, producing a **new index digest**.
- The AMD64 manifest can retain its old digest if its content did not change.
- Tag `:1.0` can be updated to point to the new index if the registry permits and the pipeline executes it.

Therefore, recording "deployed tag 1.0" is weak evidence when tags can move. Record the index digest in the release record, and when pinning the entire set of variants, reference via that digest.

General syntax example:

```text
registry.example.com/team/api@sha256:<actual-index-digest>
```

The placeholder must be replaced with the real digest from the registry before use. An **AMD64 manifest** digest cannot replace an **index** digest if you want a single reference capable of selecting multiple platforms.

### 12.2 Signatures, SBOMs, and Provenance

In a supply-chain-controlled pipeline:

- Verify base image origins for each platform, not just one build.
- Scan vulnerabilities and generate SBOMs accurately for **every variant actually released**; layer contents can differ by platform.
- Store provenance/attestations covering builder, source revision, parameters, and outputs.
- Set signing/verification policies to match the deployed artifact; understand whether your signing system attaches to the **index digest** or **manifest digests**, and ensure all platforms are covered.
- Never print registry credentials, tokens, or BuildKit secrets to CI output.
- Only reviewed jobs should hold permission to push/overwrite production composite tags.

**A valid index does not guarantee the images inside are secure.** It is merely a packaging mechanism for bundling multiple references under one distribution point.

### 12.3 Per-Architecture Security Updates

Vendor patches may arrive at different times between base images or packages for AMD64 and ARM64. A pipeline should not publish an index if a required variant is end-of-life or missing a critical patch disallowed by policy.

Re-evaluate tests/scans and create a new index after updates. Pinning digests without an update process gradually leaves artifacts outdated.

## 13. CI/CD: Designing a Multi-Platform Release Gate

Pipelines can be organized under two models.

### 13.1 Single Multi-Platform Buildx Job

```mermaid
flowchart LR
    CODE["Controlled commit"] --> TEST["Unit tests, lint, and source checks"]
    TEST --> GATE{"Pass?"}
    GATE -->|"No"| FAIL["Block release"]
    GATE -->|"Yes"| BUILD["Buildx: amd64 + arm64"]
    BUILD --> PUSH["Push index to staging registry"]
    PUSH --> CHECK["Inspect index, run per-platform runtime tests"]
    CHECK --> VERIFY{"All platforms + tests pass?"}
    VERIFY -->|"No"| FAIL
    VERIFY -->|"Yes"| RELEASE["Promote/sign/record index digest"]
```

Note that a `--push` command already writes data/tags to the registry. If policy forbids untested artifacts from appearing under public/production tags, **push to a staging tag or isolated registry area**, and promote to the official reference only after tests complete.

### 13.2 Multiple Native Jobs + Merge Job

- AMD64 job: build, test, scan, push AMD64 tag/digest.
- ARM64 job: build, test, scan, push ARM64 tag/digest.
- Aggregation job: **wait for both jobs to succeed**, verify matching commit/policy, merge index.
- Acceptance job: `imagetools inspect`, verify platform list and runtime smoke tests; sign/record index digest per policy.
- Release job: update stable tag or deploy by approved index digest.

Never let two native jobs overwrite the composite tag directly. Never run the merge job just because **one** matrix job finished.

### 13.3 Controlling Reproducibility

To prevent two variants being released from divergent sources, record:

| Component | Value to Lock or Verify |
| --- | --- |
| Source code | Commit SHA or source digest of the exact release |
| Dependencies | Lockfiles and authorized package sources |
| Dockerfile/build frontend | Reviewed version/syntax and contents |
| Base image | Platform-accurate tag/digest and variant |
| Build args | Approved values only; never pass secrets via ARG |
| Target platforms | Explicit list `linux/amd64`, `linux/arm64`, variant if needed |
| Builder | Version/driver and cross-compile/emulation method |
| Outputs | Per-platform manifest digests, composite index digest |
| Quality gates | Tests, scans, SBOMs, provenance, and acceptance results |

Splitting runners does not break consistency if these inputs are controlled. Conversely, even a single multi-platform Buildx job can become non-reproducible if base tags and dependencies are unmanaged.

## 14. Common Errors When Publishing a Multi-Platform Reference

| Symptom | Likely Cause | Check / Fix |
| --- | --- | --- |
| `no matching manifest for linux/arm64` | Index/tag missing ARM64 or wrong platform metadata | `imagetools inspect` target tag, check source and push step |
| `exec format error` when running ARM64 | AMD64 binary copied into ARM64 manifest or missing emulation | Check compile target, runtime artifact, and run native tests |
| `buildx build --platform ...` reports unsupported platform | Builder has single architecture, lacks emulation/cross-compile | `buildx inspect --bootstrap`, set up native node/QEMU/toolchain |
| `FROM` lacks manifest for target | Base image published for only one architecture | `imagetools inspect` base image, pick different base/version |
| Buildx reports multi-platform unsupported with driver/store | Driver/image store does not support requested output type | Pick matching builder, containerd image store, or `--push` |
| Multi-platform image missing from `docker images` after build | Output sits in builder cache/registry, or local store limits | Check `--push`/`--load` and builder driver |
| Two jobs push `:1.0`, leaving only one platform | Tag overwritten sequentially without an index merge job | Use intermediate tags/digests and `imagetools create` |
| `imagetools create` fails | Bad ref, missing read/write permissions, incompatible registry/media type | Check login, source manifests, registry support |
| Published tag has both platforms yet app fails on one | Variant's native library/ABI or runtime config is broken | Run smoke tests on native host for each platform |
| Push succeeds yet deployment runs old version | Deployment pins different digest/tag, pull policy, or cache | Check actual index digest in registry and deployment reference |
| Index inspect shows `unknown/unknown` | Attestation descriptor or non-runtime image entry | Check media type/annotations, distinguish from actually missing platform |
| AMD64 runs fast, ARM64 builds very slowly | QEMU emulation or native dependencies | Compare executing builder, use native ARM64 runner/cross-compile |
| Build produces two platforms yet second output skipped tests | Pipeline missed separate tests or ignored matrix failure | Gate tests per platform; merge job runs only after both pass |
| Index tag changed after signing | Re-push, one manifest replaced, metadata/attestation added | Compare signed index digest with current digest; promotion workflow |
| Registry scanner scans only one platform | Scanner does not understand index or checks default variant only | Check scan scope, run per-platform scans as required |
| Pulling Windows/Linux in same index fails | Incompatible host/OS version or isolation | Check OS platform, Windows base/host compatibility |
| `docker compose up` runs x86 image on ARM machine and fails | Compose `platform` pinned or native manifest missing | Check `platform` and index, avoid wrong pinning |
| Same tag resolves to different images across hosts | This can be expected behavior of a multi-platform index | Compare index digest and platform-specific manifest digests |

### 14.1 Systematic Diagnostic Sequence

When a container fails to run on one architecture:

1. Run `docker context show` and confirm which platform the host/runtime truly is.
2. Run `docker buildx imagetools inspect <image>` to see if the registry tag points to an index and includes the matching platform.
3. If a platform is missing, inspect the build command, builder/driver, base image, and push/merge jobs.
4. If the platform exists yet the container fails, inspect the binary, dynamic loader, OS/ABI, runtime dependencies, and logs.
5. Compare the tested digest against the deployed digest; never guess from tag names alone.
6. Check CI gates and provenance for each variant, especially with multiple runners.
7. Fix the root cause, rebuild, test natively, re-assemble, and record the **new index digest**.

Do not use tricks like renaming tags or editing platform metadata to mask a wrong binary. You must **rebuild the artifact for the right architecture**.

## 15. Performance and Resource Limits of the Merge Process

Merging manifests has a very different cost profile from actually building images. `imagetools create` mainly manipulates metadata/manifests via the registry when sources already exist; whereas `buildx build --platform ...` compiles and builds filesystems for every target, consuming CPU, RAM, and I/O.

Therefore distinguish:

- **Build bottleneck:** compiler, native dependencies, QEMU, base image pulls, cache invalidation.
- **Publish bottleneck:** uploading layers, compressing/exporting artifacts, registry latency.
- **Merge/index bottleneck:** fetching source manifests, registry auth, writing the index, job synchronization.
- **Verification bottleneck:** waiting on per-platform tests or scanners for each variant.

### 15.1 Per-Platform Caching

Cache can be shared across genuinely common steps, yet compilation outputs for AMD64 and ARM64 **are not automatically interchangeable**. BuildKit factors target platform and input contents into cache keys appropriately. Separate unchanging dependency inputs from changing source files, and scope cache mounts/remote caches properly.

Never compromise correctness by forcing two architectures to share a cache holding native binaries.

### 15.2 Scaling Builds When Needed

If QEMU is too slow, consider native ARM64 runners or multi-node builders according to permissions and infrastructure capacity. If CI loses cache due to ephemeral runners, configure `--cache-from`/`--cache-to` properly and protect registry cache permissions.

A multi-platform image does not necessarily cause each host to download **the combined size of all variants**. A typical host downloads only the config/layers of its selected manifest; the registry still stores contents for multiple platforms.

## 16. Self-Check Questions

1. **Why can a single tag serve both AMD64 and ARM64?** Because a tag can point to an index/manifest list containing descriptors for multiple per-platform image manifests.
2. **Does an index merge two binaries into one universal executable?** No. It selects among separately built, architecture-specific artifacts.
3. **Are the manifest digest and index digest identical?** No. They identify different documents by content.
4. **What does `docker buildx build --platform linux/amd64,linux/arm64 --push` do?** Builds and publishes the requested variants and creates an appropriate index reference if supported by the builder and registry.
5. **Can you create an index after two runners pushed two separate images?** Yes, using `docker buildx imagetools create` when conditions and the registry support it.
6. **If two jobs push `api:1.0` from two architectures, will they automatically merge into an index?** No. The tag may be overwritten; an explicit merge step is needed.
7. **Why is `--push` usually preferable for indexes?** Registries support storing and distributing manifests and indexes, while local image stores can have version/configuration limits.
8. **Does `--platform linux/arm64` automatically let an AMD64 machine run ARM64?** No. Compatible execution capability such as emulation or native ARM64 hardware is needed.
9. **Why inspect an index with `imagetools inspect`?** To verify the variants, platforms, and digests actually published on the registry.
10. **If an index lists both platforms, is that enough to conclude the application runs cleanly?** Not yet; verify binaries/ABI and run smoke tests on the target platforms.
11. **When is `FROM --platform=$BUILDPLATFORM` suitable?** For toolchain stages supporting cross-compilation, allowing the compiler to run on the builder's platform.
12. **If you pin an AMD64 manifest digest, does it still reference multiple platforms?** No. To pin a multi-platform index, use the **index** digest.
13. **Is an `unknown/unknown` entry always an image error?** No. It can be an attestation descriptor; inspect actual metadata.
14. **Why must image signing pay attention to the index digest?** Because changing a variant or metadata can change the index digest, and signatures must correspond to the artifact actually deployed.
15. **When one platform has not passed testing, should the full index be released?** Not if that platform is within mandatory release scope; the merge/push job should block it.
16. **What is the difference between optimizing builds and optimizing manifest merges?** Building creates per-platform artifacts, while merging mostly bundles references/metadata already created; bottlenecks differ.
17. **Does a multi-platform image force one host to download every variant?** Not necessarily; clients typically select one matching manifest to pull only required layers.
18. **When a Windows image fails to run on a host, is checking architecture alone enough?** No; OS/version/isolation and corresponding runtime constraints must also be checked.

**Key takeaway:** One published reference can serve multiple platforms via an **OCI image index/Docker manifest list**. Buildx creates real variants with `--platform` and publishes them with `--push`; alternatively, native runners build separately and **merge via `imagetools create`**. Verify **the index digest, per-platform manifest digests, and execution on target hosts**, combining testing, security scanning, and provenance before putting a multi-platform tag into production.
