# Images, Manifests, and Platform Variant Lists

A single `docker pull alpine:3.23` command can run on a Linux x86-64 server, an ARM64 machine, and many other platforms without requiring the user to pick a file to download manually. This does not mean **a single binary runs on every CPU**. A registry typically stores multiple image versions built specifically for each platform, while an **image index** (or **manifest list**) helps Docker locate the right version.

To understand this process, distinguish four things often loosely called a "Docker image": **tag**, **image index**, **image manifest**, and **blobs holding config/layers**. This lesson belongs to the **Images and Layers** chapter of the Docker module; this knowledge connects directly to Dockerfiles, BuildKit/Buildx, pull/push workflows, Docker Engine deployments, and troubleshooting runtime compatibility errors.

After this lesson, you will be able to read OCI image structures, identify each object's digest, inspect variants in a registry, understand how Docker picks a variant on pull, build `linux/amd64` and `linux/arm64` images yourself with Buildx, and diagnose causes of `no matching manifest` or `exec format error`.

## 1. The Big Picture: One Tag Can Lead to Multiple Images

```mermaid
flowchart TD
    T["Registry tag: example.org/team/api:1.0"] --> I["OCI Image Index / Docker Manifest List"]
    I --> A["Manifest: linux/amd64"]
    I --> B["Manifest: linux/arm64"]
    I --> C["Manifest: windows/amd64 (if present)"]
    A --> AC["Config JSON: amd64"]
    A --> AL["Layer blobs: amd64"]
    B --> BC["Config JSON: arm64"]
    B --> BL["Layer blobs: arm64"]
    C --> CC["Config JSON: Windows"]
    C --> CL["Layer blobs: Windows"]
```

General flow at runtime:

1. The Docker CLI sends a pull/run request for an **image reference** to the Docker daemon or corresponding image management component.
2. The registry resolves the reference (tag or digest) to a manifest/index object.
3. If it is an **index/list**, Docker selects a descriptor whose **platform is compatible** with the runtime environment or the requested `--platform`.
4. Docker fetches the **variant's manifest**, then fetches the corresponding **config** and **layer blobs**, verifies digests, and prepares the filesystem.
5. The runtime initializes the container from the matching image. The execution environment must still provide the kernel, CPU/ABI, and OS features required by the application.

An image reference can also point **directly to a single-platform image manifest**, without always going through an index. Never confuse **registry** (artifact distribution store), **image** (artifact and metadata), and **container** (running instance created from an image).

## 2. Foundational Concepts in the OCI Image Specification

The OCI (*Open Container Initiative*) standardizes how images and their components are represented so multiple tools can exchange compatible artifacts. Within the Docker ecosystem, corresponding Docker Distribution media types also exist; the structure is similar though **`mediaType` values may differ**.

| Object | Role | Key Information | Typical OCI Media Type |
| --- | --- | --- | --- |
| **Image index** | Collection of descriptors pointing to manifests, usually for multiple OS/CPUs | `manifests[]`, `annotations` | `application/vnd.oci.image.index.v1+json` |
| **Image manifest** | Describes **one specific image** | `config` and `layers[]` | `application/vnd.oci.image.manifest.v1+json` |
| **Image config** | Configuration and filesystem metadata of the image | `os`, `architecture`, `config`, `rootfs.diff_ids`, `history` | `application/vnd.oci.image.config.v1+json` |
| **Layer blob** | Distributed filesystem change data | Tar layer, usually compressed | e.g., `application/vnd.oci.image.layer.v1.tar+gzip` |
| **Descriptor** | Reference to a content object in a registry | `mediaType`, `digest`, `size`; optionally `platform`/`annotations` | Not an independent image type |

**Distinguishing reference levels:** an index lists **manifests**; a manifest lists **config** and **layers**. An image config does not contain all application bytes. Nor do layer blobs themselves state startup commands, environment, or target platform.

A **descriptor** is a pointer to content-defined data. Typical fields:

- `mediaType`: format of the referenced content.
- `digest`: hash identifying the content, typically `sha256:...`.
- `size`: byte size of the content described by the descriptor—not total disk usage of the container after unpacking.
- `platform`: platform requirements if the descriptor points to a platform-dependent object.
- `annotations`: additional metadata (if declared).

Registries and image-consuming tools use **digests** to verify retrieved bytes match the reference. This is the basis of *content-addressable storage*.

### OCI Image Manifest vs. Docker Schema 2

In real outputs, you may encounter:

| Format | Media Type |
| --- | --- |
| OCI image manifest | `application/vnd.oci.image.manifest.v1+json` |
| Docker image manifest schema 2 | `application/vnd.docker.distribution.manifest.v2+json` |
| OCI image index | `application/vnd.oci.image.index.v1+json` |
| Docker manifest list | `application/vnd.docker.distribution.manifest.list.v2+json` |

These two pairs serve corresponding roles, yet you should check the **actual media type** rather than assuming every registry returns the exact same format. Modern Docker/Buildx tools handle these common formats seamlessly.

## 3. Inside an Image Manifest: Config and Layers

An OCI image manifest for **one variant**, such as `linux/amd64`, has an abbreviated shape like this. **Digests in this example are illustrative placeholders, not real pullable values.**

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:<config-digest>",
    "size": 2048
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:<compressed-layer-1-digest>",
      "size": 4300000
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:<compressed-layer-2-digest>",
      "size": 120000
    }
  ]
}
```

An image manifest **does not necessarily contain `os` and `architecture` at the top level**; those two attributes live inside the config JSON, while an index can place `platform` in descriptors to select a variant before downloading the config.

A referenced **image config** can have the structure:

```json
{
  "architecture": "amd64",
  "os": "linux",
  "config": {
    "Env": ["PATH=/usr/local/bin:/usr/bin:/bin"],
    "WorkingDir": "/app",
    "Entrypoint": ["/app/server"]
  },
  "rootfs": {
    "type": "layers",
    "diff_ids": [
      "sha256:<uncompressed-layer-1-digest>",
      "sha256:<uncompressed-layer-2-digest>"
    ]
  },
  "history": []
}
```

Note that the JSON above has **omitted fields** for illustration. In a registry, digests must be valid and content must conform to the specific format schema.

### Compressed Layer Digests and `diff_ids` Do Not Necessarily Match

This is a point many overlook when reading manifests:

- `layers[].digest` in the manifest is normally the hash of the **distribution blob**, such as a gzip-compressed tar.
- `rootfs.diff_ids[]` in the config is the hash of the **uncompressed layer** (the raw tar data).
- Because compression alters bytes, the same layer can have a **compressed digest different from its uncompressed diff ID**.
- `history` describes build operations at the metadata level; some instructions alter metadata **without creating a filesystem layer**, so never assume every history row corresponds to a layer blob.

Layers can be shared across multiple images if their digests match. Registries and local content stores do not need to store the same blob repeatedly just because multiple tags/manifests reference it.

### Image Manifest Is Not a Container Writable Layer

A manifest describes distributed image content. When creating a container, the runtime normally adds a **separate writable layer**; any runtime changes there **do not modify the image manifest or index in the registry**. Data on volumes/bind mounts has yet another lifecycle. To inspect container filesystem differences, use `docker diff`; to inspect image structure, use appropriate inspect/history/imagetools commands.

## 4. How Do Image Index and Docker Manifest List Work?

If a publisher wants to support both Linux AMD64 and ARM64 machines, they can push **two separate image manifests** and then publish an **image index** under the same release tag.

Minimal OCI image index:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<manifest-amd64-digest>",
      "size": 714,
      "platform": {
        "os": "linux",
        "architecture": "amd64"
      }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<manifest-arm64-digest>",
      "size": 716,
      "platform": {
        "os": "linux",
        "architecture": "arm64"
      }
    }
  ]
}
```

This is an **index**, not a duplicate of all layers. The index contains only descriptors pointing to manifests with their own digests; each platform's manifest in turn points to its config and layers.

### One Tag, Multiple Concrete Artifacts

Suppose tag `registry.example.com/team/api:1.0` points to an index with digest `sha256:INDEX` (illustrative notation):

```text
api:1.0 -> index digest
             |
             +-- linux/amd64 -> manifest digest A -> config A + layers A
             |
             +-- linux/arm64 -> manifest digest B -> config B + layers B
```

Thus, the **index digest**, **AMD64 manifest digest**, **ARM64 manifest digest**, **config digests**, and **each layer digest** are all distinct values, because they hash **objects with different bytes**.

An image supporting only a single platform needs no image index: the tag can point directly to the manifest. Conversely, an index can also contain **just one manifest** if the build/publish tool chose that format; the presence of an index does not guarantee multiple runnable variants.

### An Index Is Not a List of "Running Containers"

`manifests[]` holds **artifact choices**, not replica counts, services, containers, or nodes. An image having three variants does not mean Docker will start three containers. On each pull/run, Docker selects **the variant matching the requested environment**.

## 5. Which Fields Describe a Platform?

A descriptor can include a `platform` field:

```json
{
  "os": "linux",
  "architecture": "arm",
  "variant": "v7"
}
```

In the CLI, platforms typically take the form:

```text
os/architecture[/variant]
linux/amd64
linux/arm64
linux/arm/v7
windows/amd64
```

| Field | Example | Meaning |
| --- | --- | --- |
| `os` | `linux`, `windows` | Target ABI/operating system of the image |
| `architecture` | `amd64`, `arm64`, `arm` | Target CPU architecture using common OCI/Go naming |
| `variant` | `v6`, `v7`, `v8` | Architecture variant/generation when distinction is needed |
| `os.version` | Windows version | OS version constraint of the variant, especially important for Windows containers |
| `os.features` | List of OS features | OS feature constraints where applicable |

Some common values:

- `linux/amd64`: Linux on x86-64; not synonymous with `arm64`.
- `linux/arm64`: Linux on 64-bit ARM; ARMv8/AArch64 generally belongs here.
- `linux/arm/v7`: Linux 32-bit ARM variant v7, **different** from `linux/arm64`.
- `windows/amd64`: x86-64 Windows container; must also check Windows host/image version and isolation mode.

**Platform does not mean Linux distribution.** A Debian `linux/amd64` image and an Alpine `linux/amd64` image share OS/architecture yet differ in user space, system libraries (e.g., glibc vs. musl), and dependencies. A manifest selects an artifact for the right platform; it **does not guarantee all binaries and runtime dependencies will run** on the target system.

### Linux Images Do Not Run Directly on the Windows Kernel

On Windows/macOS, Docker Desktop normally provides a virtualized Linux environment to run Linux images. The fact that `docker run alpine` works in PowerShell **does not mean** Linux binaries are executed directly by the Windows NT kernel. Similarly, setting `--platform windows/amd64` on a Linux-only container daemon does not create a Windows kernel.

For Windows images, selection is also constrained by **Windows host/image version** and **process/Hyper-V isolation**. When working with Windows containers, consult Microsoft's compatibility matrix; seeing `windows/amd64` in an index is not enough to assert an image can run on a specific host.

## 6. Which Variant Does Docker Select on `pull` or `run`?

Typical workflow:

```mermaid
flowchart TD
    R["pull/run request: image:tag"] --> M{"Where does reference point?"}
    M -->|Single manifest| S["Check manifest/image for compatible platform"]
    M -->|Index/list| I["Read descriptors in manifests[]"]
    I --> P{"Variant matching requested platform?"}
    P -->|Yes| S
    P -->|No| E["Error: no matching manifest found"]
    S --> B["Download needed config and layer blobs"]
    B --> C{"Can host/runtime execute binary?"}
    C -->|Yes| X["Start container"]
    C -->|No| F["May hit exec format error / runtime error"]
```

When `--platform` is omitted, Docker normally uses the matching platform of the **daemon/host executing the container**. When passing the flag, you explicitly request the desired variant:

```bash
# Pull the linux/amd64 variant if provided by registry:
docker pull --platform linux/amd64 alpine:3.23

# Pull the linux/arm64 variant (does not mean this machine can run it natively):
docker pull --platform linux/arm64 alpine:3.23
```

**A successful pull does not guarantee a successful run.** On an AMD64 machine, successfully pulling an ARM64 image does not teach an x86-64 CPU how to understand ARM64 binaries. Running cross-architecture requires appropriate runtime emulation; emulation may be unavailable or reduce performance.

When running:

```bash
docker run --rm --platform linux/amd64 alpine:3.23 uname -m
```

This command succeeds only when the daemon/runtime supports running the selected variant. Output `x86_64` inside the container reflects what `uname` sees in that environment; on an ARM64 host, pay attention to emulation modes and the actual OS.

### Errors to Distinguish: Variant Selection vs. Binary Execution

| Issue | When Does It Happen? | How to View It |
| --- | --- | --- |
| **No matching manifest** | Index/tag lacks a descriptor matching the needed platform (or platform info is rejected) | Failure at **artifact selection** step |
| **Exec format error** | Image was selected/fetched, yet binary or entrypoint mismatches CPU architecture/format, or script lacks valid interpreter | Failure at **execution** step |
| **Missing library/loader error** | Image matches OS/CPU, yet app lacks user-space dependencies | **In-image runtime** compatibility error |
| **Windows host/image mismatch** | Windows variant incompatible with host version/isolation | **OS/kernel** compatibility error |

If a single tag has variants for AMD64 and ARM64, Docker selects one variant per platform. It never merges AMD64 and ARM64 layers into a third hybrid image.

## 7. Distinguishing Tag, Manifest Digest, Index Digest, and Image ID

| Concept | Illustrative Example | Which Object It Identifies | Consequence |
| --- | --- | --- | --- |
| **Tag** | `team/api:1.0` | Reference name in registry/local store | Can be updated to a different digest |
| **Index digest** | `sha256:<index-hash>` | Bytes of the index/list | Pins the exact list of descriptors/variants in the index |
| **Manifest digest** | `sha256:<manifest-hash>` | Bytes of one variant's manifest | Pins exact config and layers referenced by that manifest |
| **Config digest / local image ID** | `sha256:<config-hash>` | Bytes of image's config JSON | Distinguishes image configurations; local `docker image inspect .Id` is usually config digest |
| **Layer digest** | `sha256:<blob-hash>` | Bytes of distributed layer blob | Enables verifying/reusing individual layers |

Because each level has its own digest, when running:

```bash
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' alpine:3.23
```

The `Id` field is the **local image ID**, normally matching the config digest of the locally stored image; it is **not synonymous with** the multi-platform index digest on the registry. `RepoDigests` in inspect output can provide repository-qualified digest references, though you must check image store/pull context to tell whether it is an index or manifest.

### Tags Can Change, Digests Bind to Content

Example:

```text
team/api:stable  -> index digest X    (today)
team/api:stable  -> index digest Y    (after tag update)
```

If you need to reproduce the exact set of artifacts at release time, pull by index digest:

```bash
# Replace <index-sha256> with a real digest from the registry:
docker pull registry.example.com/team/api@sha256:<index-sha256>
```

You cannot run that command verbatim until replacing the sample repository and digest. Pinning the **index digest** fixes the set of variants referenced by the index. Pinning a **single manifest digest** fixes one specific artifact; if you take a Linux AMD64-only manifest to an ARM64 host, no ARM64 substitute is automatically available.

Note that a digest proves **exact artifact bytes** per hash, without certifying the artifact was built securely, comes from a trusted source, or has no vulnerabilities. Combine with publisher verification, signatures/attestations, and security scanning as needed.

## 8. Hands-On: Reading Indexes and Manifests in a Registry

The following commands require the Docker CLI with the Buildx plugin, connectivity to an accessible registry, and working networking. `alpine:3.23` is used for illustration; **digests and platform lists in live output may change** when tags/registries update. Never copy example digests into production applications.

### Step 1. View the Variant List of a Tag

```bash
docker buildx version
docker buildx imagetools inspect alpine:3.23
```

Output may include:

```text
Name:      docker.io/library/alpine:3.23
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:<index-digest>

Manifests:
  ...
  Platform: linux/amd64
  ...
  Platform: linux/arm64
  ...
```

**This is an illustrative structure**: printed formatting, media types, variant counts, and digests depend on the live artifact. Read `MediaType` to tell whether the reference is an index/list or a manifest; read each `Platform` to see which variants the registry serves.

### Step 2. View Raw JSON

```bash
docker buildx imagetools inspect --raw alpine:3.23
```

If the output is an **index**, the JSON contains `manifests[]`; each element has `digest`, `size`, `mediaType`, and `platform` where applicable. If the output is a **single manifest**, the JSON instead contains `config` and `layers[]`.

In environments with `jq`, summarize the platform list from an index:

```bash
docker buildx imagetools inspect --raw alpine:3.23 \
  | jq -r '.manifests[] | [(.platform.os // "?"), (.platform.architecture // "?"), (.platform.variant // "-"), .digest] | @tsv'
```

This `jq` command works properly only when the reference returns an index with `manifests[]`. If the tag points directly to a single manifest, that field does not exist and you should read `config`/`layers` per manifest structure.

### Step 3. View the Manifest of One Variant

From Step 2's output, pick the descriptor with `platform.os=linux` and `platform.architecture=amd64`, and grab **that manifest's own digest**. Then run:

```bash
# Replace <manifest-digest> with the real manifest digest (64 hex chars).
docker buildx imagetools inspect --raw \
  docker.io/library/alpine@sha256:<manifest-digest>
```

Now you will see `config` and `layers[]` of **one variant**, rather than the index's `manifests[]` array. Inspect the `layers[]` entries to understand which blobs make up a single-platform image.

### Step 4. Compare the Registry Index with the Local Image

```bash
docker pull alpine:3.23
docker image inspect --format \
  'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' \
  alpine:3.23

docker image history alpine:3.23
```

- `imagetools inspect` queries objects in the **registry**.
- `docker image inspect` describes the image stored/resolved locally by the active Docker daemon's image store.
- `docker image history` presents readable image construction history, not the multi-platform manifest list in the registry.

**Do not use `docker images` or a single `image inspect` line as proof that a tag has all variants on the registry.** A Docker Engine may pull only the variant needed to run, while the registry holds many other variants.

### Step 5. Switch Platform Requests and Observe

```bash
docker pull --platform linux/amd64 alpine:3.23
docker pull --platform linux/arm64 alpine:3.23
```

The two commands request two different variants. Local behavior depends on the Docker image store, daemon platform, and Docker version; older image stores may not retain multiple variants under the same tag as you might expect. Use `imagetools inspect` to verify **registry contents** when researching multi-platform images.

## 9. BuildKit/Buildx Lab — Publishing Your Own Multi-Platform Linux Image

This section walks through creating a minimal Go program that simply prints the OS and CPU architecture it was compiled for. The goal is to observe **different binaries** behind a single multi-platform tag.

### Step 1. Create Source Code

Create `main.go`:

```go
package main

import (
    "fmt"
    "runtime"
)

func main() {
    fmt.Printf("binary target: %s/%s\n", runtime.GOOS, runtime.GOARCH)
}
```

Create `Dockerfile` in the same directory:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

WORKDIR /src
COPY main.go .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/hello main.go

FROM scratch
COPY --from=build /out/hello /hello
ENTRYPOINT ["/hello"]
```

Explanation:

- `FROM --platform=$BUILDPLATFORM` uses an environment capable of running the Go compiler on the builder's native platform.
- BuildKit provides `TARGETOS` and `TARGETARCH` build arguments for the target platform; `ARG` must be declared inside the stage that uses them.
- `GOOS`/`GOARCH` instruct the Go compiler to produce a binary for the target. `CGO_ENABLED=0` lets this small program avoid needing dynamic C libraries in the final image.
- `FROM scratch` creates a minimal final image containing only the binary; there is no shell/`ls`/`cat`. Thus do not use `docker exec ... sh` in this example.

Cross-compilation of this minimal Go program **does not guarantee** every Go project using CGO, native dependencies, or every language cross-builds as easily.

### Step 2. Build One Local Variant to Test

```bash
docker buildx build -t platform-demo:local --load .
docker run --rm platform-demo:local
```

If the default builder can export to the local image store, the command loads **one variant matching the build environment** and prints something like `binary target: linux/amd64` or `binary target: linux/arm64`. `--load` suits **single-platform** output; loading multiple platforms into the local image store depends on store/driver type.

### Step 3. Build and Push Two Variants Under One Tag

The example below requires a real registry, push permissions, and a builder capable of multi-platform builds. Replace `registry.example.com/team/platform-demo:1.0` with a repository you own; if the registry requires authentication, run `docker login` appropriately beforehand.

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/platform-demo:1.0 \
  --push .
```

On success, Buildx pushes each platform's artifacts to the registry and publishes an index/list so tag `:1.0` references them. The example Dockerfile uses **Go cross-compilation**, though Buildx itself can use other approaches such as multi-node builders or emulation when needed.

With a single-architecture builder, `RUN` steps executing native tools for another target may require QEMU/binfmt or cross-compilation. **Merely passing `--platform` does not automatically solve all binary dependencies.**

### Step 4. Verify the Pushed Artifact

```bash
docker buildx imagetools inspect \
  registry.example.com/team/platform-demo:1.0

docker buildx imagetools inspect --raw \
  registry.example.com/team/platform-demo:1.0
```

Inspect `manifests[]` and look for at least the `linux/amd64` and `linux/arm64` variants if the build succeeded as requested. Additional descriptors for **provenance/attestation** may be present; those entries are not necessarily runnable variants.

On an environment capable of executing it:

```bash
docker run --rm --platform linux/amd64 \
  registry.example.com/team/platform-demo:1.0
```

Expected output is `binary target: linux/amd64`. To verify the ARM64 variant, prefer running on an actual ARM64 host or a properly configured emulation environment; do not treat a successful pull as sufficient runtime testing.

### Step 5. Understand Image Store Limitations

Docker Desktop and modern Docker Engine versions using the **containerd image store** handle multi-platform images better. Some systems upgraded from older Docker versions still use the **classic image store**, which has limitations storing multi-platform images locally. When encountering errors loading multi-platform results locally, you can:

- Push the multi-platform image to a registry with `--push`.
- Use an appropriate `docker-container` builder when an isolated BuildKit environment is needed.
- Check and consider configuring the containerd image store per your Docker Engine documentation and version.

Do not conclude a build failed simply because `docker images` shows only one platform locally. Distinguish **builder**, **image store**, and **actual published artifacts in the registry**.

## 10. Multi-Platform Implications for Compose and Kubernetes

### Docker Compose

Compose can request a specific platform for a service:

```yaml
services:
  api:
    image: registry.example.com/team/platform-demo:1.0
    platform: linux/amd64
```

The `platform` field helps Docker pick the right artifact, yet **does not provide CPU emulation or a Linux kernel if the host lacks them**. If you want an image to run natively on both AMD64 and ARM64 machines, publish an index containing both variants and avoid hardcoding `platform` unnecessarily.

A Compose service can also use `build.platforms` when building multiple variants; understand your builder and image export capabilities in the deployment environment. **`platform` on a service does not mean Compose automatically creates a missing variant if the registry lacks it.**

### Kubernetes

Kubernetes normally pulls images on each node via the container runtime. A shared image reference backed by a multi-platform index can be used by both `linux/amd64` and `linux/arm64` nodes; each node's runtime fetches the compatible variant.

Example requesting a Pod to run on Linux ARM64:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-arm64
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: arm64
  containers:
    - name: app
      image: registry.example.com/team/platform-demo:1.0
```

This manifest is an example only and requires the cluster to **actually have ARM64 nodes**, image pull permissions, and compatible runtime support. Adding a selector prevents scheduling the Pod onto an incompatible architecture node; it does not substitute for publishing a valid ARM64 variant.

When using Windows images, also factor in Windows node compatibility, OS versions, and isolation rules. Kubernetes **does not automatically recompile binaries** if the manifest list lacks a variant for the selected node.

## 11. Do Not Misinterpret `unknown/unknown` in an Image Index

In some indexes published by BuildKit, you may see descriptors with:

```json
{
  "platform": {
    "os": "unknown",
    "architecture": "unknown"
  },
  "annotations": {
    "vnd.docker.reference.type": "attestation-manifest"
  }
}
```

This may be an **attestation manifest** or metadata for provenance/SBOM, **not a runnable image** for an exotic architecture. Therefore:

- Do not count every element in `manifests[]` as a runnable platform.
- Inspect `mediaType`, `platform`, and `annotations` to separate runnable image manifests from related artifacts/attestations.
- Do not delete the index or disable provenance simply because `unknown/unknown` appears without inspecting the structure first.
- When verifying AMD64/ARM64 support, look for descriptors that genuinely have `platform.os=linux` and the matching `architecture`, then verify their manifests/configs/layers.

An OCI image index can reference objects serving purposes beyond runnable images. Properly reading metadata fields avoids falsely concluding a build broke.

## 12. Troubleshooting Manifest Selection and Image Execution

### Investigation Workflow

1. **Identify Docker Engine/context.** Run `docker context show` and `docker info --format '{{.OSType}}/{{.Architecture}}'`. With Docker Desktop, results reflect the selected Docker Engine backend, not necessarily the personal host OS.
2. **Read the index from the registry.** Run `docker buildx imagetools inspect IMAGE:TAG` and `--raw` to see descriptors and platforms.
3. **Verify the exact reference used.** Check whether it is a tag or digest, and whether the digest belongs to an index or single manifest. Never confuse `docker image inspect .Id` with an index digest.
4. **Compare OS/CPU.** Check `linux/amd64`, `linux/arm64`, variants, and Windows `os.version` if applicable.
5. **Check executability.** If the manifest exists yet still fails, inspect entrypoint, binary format, dynamic loader, user-space libraries, and emulation availability.
6. **Fix the artifact source.** Build/push the right platform, update the Dockerfile or runtime configuration, then re-verify the index and test on the target platform.

### Common Error Table

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| `no matching manifest for linux/arm64` | Tag has only AMD64 or index lacks ARM64 descriptor | Build/push `linux/arm64` and verify the index |
| `image with reference ... was found but does not match specified platform` | Pulled/stored image mismatches requested platform | Check reference, platform, local store, and re-pull right variant |
| `exec format error` | Binary incompatible with CPU, script entrypoint lacks shebang, or wrong format | Check OS/arch, binary, shebang; cross-build for exact target |
| Container starts yet reports missing loader/library | User-space dependency missing in final image | Pick matching base or package runtime dependencies properly |
| `docker buildx build --platform ... --load` fails to save multi-platform | Local builder/image store does not support that output type | Use `--push` or a suitable containerd image store/driver |
| `imagetools inspect` shows `unknown/unknown` | Likely a provenance/attestation manifest | Check annotations/mediaType; verify runnable variants separately |
| `docker image inspect` shows one OS/arch despite registry having two | Local store represents one specific variant | Use `imagetools inspect` to view the registry index |
| Windows image has `windows/amd64` yet fails to run | Windows host/image build or isolation mismatch | Check Microsoft compatibility matrix; pick right image/mode |
| `stable` tag pulls different image between runs | Tag was repointed to a new index/manifest digest | Pin release digests, record artifacts, and verify |
| Multi-platform build fails at `RUN` step | Builder cannot execute target binary or code is platform-dependent | Use cross-compilation, multi-node builders, or proper emulation |

### Scenario A — CI Builds on AMD64, Production Runs on ARM64

Previously the pipeline ran only `docker build -t team/api:1.0 .` on an AMD64 runner and pushed. On an ARM64 server, pulling may report a missing `linux/arm64` manifest. The sustainable fix is verifying the app supports ARM64, using Buildx to build both platforms, pushing an index to the registry, and **running tests on a representative ARM64 host**. Do not merely tweak `--platform` in Compose.

### Scenario B — Same Tag, Different Outcomes

Machine A pulled `api:stable` yesterday; machine B pulled it today; the tag may have moved to a different digest. When investigating, collect **actual index/manifest digests** and image IDs from each machine. To reproduce accurately, use verified digests rather than mutable tag names.

### Scenario C — Succeeds on x86-64, Fails in ARM64 Image

The index contains both `linux/amd64` and `linux/arm64`, pulls cleanly on an ARM64 machine, yet entrypoint throws `exec format error`. The ARM64 image might **accidentally contain an AMD64 binary** because the Dockerfile `COPY`-ed a prebuilt binary from an x86-64 runner. Inspect the artifact inside the ARM64 variant and fix the build pipeline using `TARGETARCH`; merely having an `arm64` descriptor does not guarantee the bytes inside match the architecture.

## 13. Supply-Chain Security and Reproducibility

The image index is an important layer of **security assurance** in the container supply chain:

- **Record releases:** store image reference, index digest, per-platform manifest digests, and release timestamp. This pinpoints the exact deployed artifacts.
- **Scan every variant:** AMD64 and ARM64 images may use different binaries/base images; vulnerability scan results for one variant do not automatically cover the entire index.
- **Verify provenance/SBOM:** attestations can bind to individual image manifests or appear in the index; inspect your tool's actual publishing model. Do not treat the mere presence of an attestation entry as sufficient proof of trustworthiness.
- **Pin digests where reproducibility matters:** tags can move; digests enforce the exact referenced content. Verify trusted origin and signatures when policy demands.
- **Control base images and BuildKit:** if a stage uses `$BUILDPLATFORM` to run a compiler, still ensure output genuinely targets `$TARGETOS/$TARGETARCH` and is tested.
- **Do not confuse multi-platform with multi-environment:** an index selects images for OS/CPU; it does not solve secrets, volumes, networks, database architecture, CPU/RAM limits, or Docker Compose/Kubernetes rollouts.

A practical release strategy is: **build → test per platform → publish index → inspect manifests/digests → verify provenance and run security scans → deploy verified reference → monitor runtime**. When incidents arise, separate artifact/platform issues from application and infrastructure issues.

## 14. Self-Check Questions and Exercises

**Question 1.** How does an image index differ from an image manifest? State the roles of `manifests[]`, `config`, and `layers[]`.

**Question 2.** Tag `team/api:1.0` has an index containing `linux/amd64` and `linux/arm64`. When an ARM64 machine runs that image, does Docker pull both layer sets or only one?

**Question 3.** Why does `docker image inspect .Id` usually differ from the top-level digest printed by `docker buildx imagetools inspect`?

**Question 4.** A descriptor states `linux/arm/v7`. Is it synonymous with `linux/arm64`? Why or why not?

**Question 5.** A registry has an index with an AMD64 descriptor but no ARM64 descriptor. Does running `docker run --platform linux/arm64 ...` automatically build an ARM64 binary?

**Question 6.** The manifest contains `layers[].digest` and the config contains `rootfs.diff_ids[]`. Why can these two sets of hashes differ?

**Question 7.** After running Buildx, you see `linux/amd64`, `linux/arm64`, and `unknown/unknown` in the index. Have three runnable variants definitely been published?

**Question 8.** When building with `FROM --platform=$BUILDPLATFORM`, why does a Go program still need `GOOS=$TARGETOS GOARCH=$TARGETARCH`?

**Question 9.** An image has a valid ARM64 descriptor in the index yet still hits `exec format error` on ARM64. Name two possible causes.

**Question 10.** Outline a verification workflow for a multi-platform image before deploying to a cluster containing both x86-64 and ARM64 nodes.

### Suggested Answers

1. An index points to a set of manifest/artifact descriptors, usually for multiple platforms; a single-variant manifest points to the config and layers of one specific image.
2. It selects the matching **ARM64** manifest and its corresponding blobs; it does not merge both images.
3. `.Id` is normally the **local config JSON** digest, whereas the top-level index digest hashes the **index JSON**.
4. No. `arm/v7` is a **32-bit** ARM variant, distinct from 64-bit `arm64`.
5. No. `--platform` requests selecting an artifact; a new variant must be built/published or a compatible execution method used.
6. Manifests normally reference **compressed** blobs, whereas `diff_ids` hash **uncompressed** layers.
7. No. `unknown/unknown` can be metadata/attestations; read mediaType/annotations and identify runnable images.
8. `BUILDPLATFORM` chooses where the compiler runs; `TARGETOS/TARGETARCH` chooses the **output binary's** platform.
9. An x86-64 binary may have been mistakenly copied into the ARM64 image, an entrypoint script may lack a valid interpreter/shebang, or dependencies may have the wrong architecture.
10. Inspect the index/raw manifests, verify per-platform descriptors, run **native** tests on each architecture, scan/verify image provenance, record digests, and deploy version-controlled references.

## Official References

- [OCI Image Specification — Image Manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md): describes config/layers and image manifests.
- [OCI Image Specification — Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md): `manifests[]`, descriptors, platforms, and media types.
- [OCI Image Specification — Image Configuration](https://github.com/opencontainers/image-spec/blob/main/config.md): `os`, `architecture`, `rootfs.diff_ids`, `history`.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): Buildx, platforms, builders, and image stores.
- [Docker Docs — buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspecting indexes/manifests directly from registries and `--raw`.
- [Docker Docs — Image annotations](https://docs.docker.com/build/metadata/annotations/): annotations on index/manifest descriptors.
- [Docker Docs — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): viewing image metadata stored in the local Docker daemon.
- [Docker Docs — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): pulling images and selecting platforms.

**Key takeaway:** an image reference can point to a **single manifest** or an **index/list** containing multiple descriptors. The index selects a variant by platform; each manifest references that variant's config and layers; each level has its own digest. When troubleshooting or releasing, check **the right artifact level**, cross-check actual OS/CPU of the execution environment, and validate builds on every target platform.
