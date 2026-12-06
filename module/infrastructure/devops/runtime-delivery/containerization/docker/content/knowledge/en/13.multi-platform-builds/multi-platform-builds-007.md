# Inspecting Manifests and Selecting the Right Variant When Pulling

## 1. Why Inspect Manifests Before Pulling an Image?

A team releases an application as `registry.example.com/team/api:1.8.0`. A developer's laptop uses an ARM64 CPU, the CI machine uses AMD64, and production servers run Linux/AMD64. The same image name does not necessarily mean all three machines receive **the same binary or the same filesystem layers**: the registry may serve an **image index** containing multiple variants, each suited to a specific operating system and CPU architecture.

On an ARM64 machine, Docker can automatically choose `linux/arm64`; on an AMD64 Docker Engine, Docker typically chooses `linux/amd64`. If the image only provides ARM64 while a system requests AMD64, pulling may report `no matching manifest`. Trying to execute an incompatible binary without a compatibility mechanism can trigger `exec format error`.

This lesson belongs to the **Multi-Platform Builds** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Being able to read image manifests and select the right variant supports operating Docker Engine, BuildKit/Buildx, controlling images/layers, deploying with Compose, troubleshooting architecture errors, and maintaining supply chain traceability across releases.

After this lesson, you will be able to:

1. Distinguish an **OCI image index/manifest list** from a per-platform **image manifest**.
2. Read the `os`, `architecture`, `variant`, `mediaType`, and `digest` fields of a manifest descriptor.
3. Determine the true platform of the **Docker daemon/target host**, avoiding confusion with the CPU running the Docker CLI.
4. Inspect registry images with `docker buildx imagetools inspect` and pulled image details with `docker image inspect`.
5. Explicitly select variants using `docker pull --platform`, `docker run --platform`, or Compose's `platform` field when needed.
6. Explain the difference between **pinning an index digest** and **pinning a per-platform manifest digest**, along with cross-architecture execution limits.
7. Diagnose missing manifests, OS/CPU mismatches, absent emulation, local cache quirks, and registry permissions.

> Commands focus on **Linux containers**. Docker Desktop on Windows/macOS typically runs a Linux daemon inside a VM, so the image OS can be `linux` even when the desktop OS is Windows or macOS. Placeholder domains and digests in examples are illustrative only; never use them verbatim to pull real artifacts.

## 2. What Is a Platform: OS, Architecture, and Variant?

In the OCI ecosystem, an image descriptor can attach platform metadata:

```json
{
  "platform": {
    "os": "linux",
    "architecture": "arm",
    "variant": "v7"
  }
}
```

Platform names are typically formatted as:

```text
os/architecture[/variant]
```

Examples:

| Platform | Meaning | Notes |
| --- | --- | --- |
| `linux/amd64` | Linux, x86-64 (AMD64) architecture | Common on Intel/AMD x86-64 servers |
| `linux/arm64` | Linux, AArch64 architecture | Common on ARM servers, Apple Silicon running Linux containers |
| `linux/arm/v7` | Linux, 32-bit ARM variant v7 | **Differs** from ARM64; requires 32-bit ARM image support |
| `linux/386` | Linux, 32-bit x86 | Not synonymous with AMD64 |
| `windows/amd64` | Windows containers on AMD64 | Requires compatible Windows container environment; also has OS version constraints |

Some systems show `linux/arm64/v8` for ARM64; variant info may or may not appear depending on the image descriptor/tool. Do not treat display differences as definitive proof two binaries are incompatible: examine the descriptor and actual runtime.

Key points:

- **OS** is not solely the laptop's OS. The Docker CLI may run on Windows/macOS while the Docker daemon runs Linux containers.
- **Architecture** must match the CPU instruction set used by the binary, or have a supported emulation/translation mechanism.
- **Variant** helps when one CPU family has distinct sub-variants, notably 32-bit ARM.
- Beyond these three fields, on Windows, metadata like `os.version` can affect image selection/execution; matching the string `windows/amd64` alone may not suffice.
- Platform recorded in a manifest is **distribution metadata**, not a substitute for verifying the real executable. If a publisher tags metadata wrongly or ships an incompatible binary, pulling may succeed while the container fails to run properly.

### 2.1. Distinguishing host platform, builder platform, and target platform

Docker workflows typically involve three contexts:

| Term | Question It Answers |
| --- | --- |
| Docker CLI host | Which machine is the terminal/laptop running the command on? |
| Docker daemon/runtime platform | In which environment will Docker Engine pull, store, and run containers? |
| Build target platform | Which OS/architecture is Buildx trying to build the image for? |

For example, you use a macOS/ARM64 laptop, yet `docker context` points to a remote Linux/AMD64 Docker daemon. A `pull` processed by that daemon automatically picks `linux/amd64`, not `darwin/arm64` or `linux/arm64`. Therefore, verify the **Docker context and Engine** before trying to override platforms.

## 3. OCI Image Index and Manifest: Multi-Platform Image Distribution Structure

A repository and tag can point to an **image index**; this index lists manifests for different platforms.

```mermaid
flowchart TD
    Tag["registry/team/api:1.8.0\nMutable tag"] --> Index["OCI image index\nIndex digest"]
    Index --> AMD["Manifest linux/amd64\nSeparate AMD digest"]
    Index --> ARM["Manifest linux/arm64\nSeparate ARM digest"]
    Index --> ARMv7["Manifest linux/arm/v7\nSeparate ARMv7 digest"]
    AMD --> C1["AMD64 Image config\nImage ID"]
    AMD --> L1["AMD64 Layers"]
    ARM --> C2["ARM64 Image config\nImage ID"]
    ARM --> L2["ARM64 Layers"]
    ARMv7 --> C3["ARMv7 Image config\nImage ID"]
```

An **image index** is a catalog of descriptors. Each descriptor specifies digest, media type, size, and usually platform metadata so the client picks the right manifest. An **image manifest** describes the image config and layer blobs of one specific variant.

Two common media type pairs:

| Object | OCI Media Type | Docker v2 Equivalent |
| --- | --- | --- |
| Image index / manifest list | `application/vnd.oci.image.index.v1+json` | `application/vnd.docker.distribution.manifest.list.v2+json` |
| Image manifest | `application/vnd.oci.image.manifest.v1+json` | `application/vnd.docker.distribution.manifest.v2+json` |

An image tag does not have to point to an index: it can point **directly to a single-platform manifest**. In that case, requesting another platform unsupported by that manifest will fail even though the tag exists.

### 3.1. A minimal image index

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<digest-amd64>",
      "size": 2048,
      "platform": {
        "os": "linux",
        "architecture": "amd64"
      }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<digest-arm64>",
      "size": 2048,
      "platform": {
        "os": "linux",
        "architecture": "arm64"
      }
    }
  ]
}
```

This is **mock JSON** for learning the structure, not a valid document to push to a registry since digests are placeholders. In a real index, each digest must hold the actual checksum of the referenced manifest and `size` must match.

To select `linux/arm64`, Docker reads the descriptor list and locates the manifest with matching platform; it then pulls the config and layers of the **ARM64 manifest** rather than mixing layers across architectures.

### 3.2. Descriptors may exist that are not runnable images

Some indexes published by Buildx include extra descriptors for **attestations**, SBOMs, or metadata; inspection tools may show `unknown/unknown` or corresponding annotations.

That **is not necessarily a broken CPU architecture**. Read `mediaType`, `platform`, and annotations to separate runnable manifests from supply chain evidence descriptors. Do not count every element in `manifests` as a runnable OS/CPU variant.

### 3.3. Same index digest with different Image IDs is normal

The registry digest of an image index and the Image ID of a pulled image are different values:

```text
Index digest       = sha256(OCI index JSON bytes)
Manifest digest    = sha256(platform manifest JSON bytes)
Image ID           = sha256(image config JSON bytes)
Layer blob digest  = sha256(layer blob bytes, typically compressed data)
```

An AMD64 machine and an ARM64 machine can both request `repo@sha256:<index-digest>` yet end up with **different** local Image IDs because each machine fetches the config of its selected variant. This is not evidence that the registry served the wrong release.

## 4. Determining Which Platform Docker Engine Pulls Images For

Before inspecting a registry image, know **which daemon** commands will run against:

```bash
docker context ls
docker version
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
```

`docker context ls` identifies endpoints/contexts. `docker version` shows Client and Server info. `docker info` fetches Docker Engine/daemon system info, including server OS and architecture per API/Engine reporting.

**Practical distinctions:**

- A terminal on Windows using Docker Desktop in **Linux containers** mode may show `os=linux` and `arch=x86_64` or `aarch64` depending on the Engine.
- A terminal on an Apple Silicon macOS machine typically uses an ARM64 Linux daemon inside Docker Desktop, even though the host OS is macOS.
- A CLI on an ARM64 laptop using `docker context use ...` to connect to a remote AMD64 daemon: images are selected by **the daemon** when `--platform` is omitted.
- When `--platform` is given, you request a specific platform; that request must still be supported by the registry and fulfilled by the Docker/worker environment.

Docker Engine's `.Architecture` display may differ from normalized platform strings—for example `x86_64` vs. `amd64` or `aarch64` vs. `arm64`. To be certain of the architecture, examine both daemon info and `os/architecture` from image metadata.

On Linux hosts, `uname -m` helps find the CPU architecture of the **machine running the command**, yet is **insufficient** when the Docker daemon is remote. If run inside a container or VM, `uname -m` may also reflect the kernel/runtime environment or active emulation. Identify the Docker target first.

## 5. Inspecting Registry Manifests with Buildx imagetools

### 5.1. Confirm Buildx is available

```bash
docker buildx version
docker buildx ls
```

If `docker buildx` is unavailable, install/enable the Buildx plugin compatible with your Docker CLI or choose an organization-approved registry inspection tool. Never assume every Docker version bundles identical features.

### 5.2. Inspecting remote index and platform list

Use a public image as a sample:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

This command queries image metadata on the registry; normally **without downloading full filesystem layers to the local Docker Engine**. Depending on registry, plugin, and artifact structure, output may resemble:

```text
Name:       docker.io/library/alpine:3.21
MediaType:  application/vnd.oci.image.index.v1+json
Digest:     sha256:<index-digest>

Manifests:
  Name:     docker.io/library/alpine@sha256:<amd64-manifest-digest>
  Platform: linux/amd64
  ...
  Name:     docker.io/library/alpine@sha256:<arm64-manifest-digest>
  Platform: linux/arm64
  ...
```

This is **structural illustrative output**, not a verbatim capture at read time. Images/tags may change per publisher policy; rely on the output on your own machine.

How to read it:

1. `Name`: requested repository and tag/digest.
2. `MediaType`: indicates whether the top-level object is an image index or an image manifest.
3. `Digest`: checksum of the top-level object (index digest if it is an index).
4. `Manifests`: descriptors referencing child manifests.
5. `Platform`: OS/architecture/variant of each manifest, used for variant selection.

If output lacks a `Manifests` section and `MediaType` is a single-platform manifest, do not conclude the image supports every architecture. Inspect the image config/descriptor of that specific manifest.

### 5.3. Viewing raw manifest/index JSON

```bash
docker buildx imagetools inspect --raw \
  docker.io/library/alpine:3.21
```

`--raw` is useful when checking exact fields like `manifests`, `platform`, `os`, `architecture`, `variant`, `mediaType`, and digests, or reading descriptors with attestation annotations.

If `jq` is available, you can filter the JSON. This is **optional**; no extra tools need to be installed just to inspect an image:

```bash
docker buildx imagetools inspect --raw \
  docker.io/library/alpine:3.21 \
  | jq -r '.manifests[]? | [.platform.os, .platform.architecture, (.platform.variant // "-"), .digest] | @tsv'
```

If the top-level object is a single manifest, the JSON lacks `manifests` so the filter above lists no variants; check `mediaType` or use standard inspect. If the index includes `unknown/unknown` attestations, filter and inspect further rather than trusting every line as a runnable platform.

**Audit note:** Do not rely only on mutable tags when proving an exact prior release was deployed. Use `repository@digest` references recorded at publish time to verify the exact artifact.

## 6. Other Inspection Methods and Their Limits

### 6.1. `docker manifest inspect`

Docker CLI provides the `manifest` command group on supporting versions/configurations:

```bash
docker manifest inspect docker.io/library/alpine:3.21
```

This can also return manifest list/index metadata. Depending on Docker CLI version, registry access, output formatting, and support status may differ from Buildx imagetools. For Buildx-oriented learning, prefer `docker buildx imagetools inspect` when inspecting remote artifacts.

If the image resides in a private registry:

```bash
# Replace the name below with a real repository you are authorized to access.
docker buildx imagetools inspect \
  registry.example.com/team/api:1.8.0
```

Private registries may require `docker login` or a configured credential helper. Never embed usernames/passwords or access tokens directly in Dockerfiles, logs, or shared command examples.

### 6.2. `docker image inspect` reads local images, not the remote index

After pulling an image:

```bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  alpine:3.21

docker image inspect \
  --format 'tags={{json .RepoTags}} digests={{json .RepoDigests}}' \
  alpine:3.21
```

This command reads metadata from **the image store the Docker CLI is connected to**, usually reflecting the image/config of a single locally stored platform. It **does not prove** the registry holds other platform variants. `.Id` is the config digest, whereas `.RepoDigests`, if populated, typically lists recorded `repository@manifest/index` digests.

A freshly built local image may have `RepoDigests=[]`; that does not mean the image lacks an Image ID or valid filesystem. To inspect the registry's full platform set, read the index with imagetools.

Across different image stores/drivers, Docker may store or display multiple variants of an image reference differently. Do not assume a traditional image store can keep two platforms under **the same tag** and query them simultaneously the way a multi-platform-capable store does.

### 6.3. `docker buildx imagetools inspect` and `docker pull` answer two questions

| Command | Primary Question | Effect |
| --- | --- | --- |
| `docker buildx imagetools inspect repo:tag` | Which manifests/platforms does the registry advertise? | Reads remote metadata; does not pull filesystems to run |
| `docker buildx imagetools inspect --raw repo:tag` | What is the exact raw JSON descriptor/mediaType/digest? | Shows raw registry representation |
| `docker pull repo:tag` | Fetch the image matching the daemon/default platform | May download and update the tag in the image store |
| `docker pull --platform linux/arm64 repo:tag` | Select the Linux/ARM64 variant of the image | Pulls manifest/layers for the requested platform if registry has it |
| `docker image inspect repo:tag` | Which OS/architecture/Image ID does the local image have? | Does not prove the full remote platform list |
| `docker run --platform ... repo:tag` | Create/run container with specified platform | Requires compatible image and runtime; does not create emulation |

Reliable practice: **inspect remote platforms first → read/select daemon platform → pull intentionally → verify local image → run only if runtime can execute it**.

## 7. Selecting a Variant on Pull with `--platform`

When an image tag references an index with multiple manifests, Docker typically picks the platform matching the Docker Engine/daemon. To explicitly pick a platform, use:

```bash
docker pull --platform linux/amd64 \
  docker.io/library/alpine:3.21
```

This requests the Linux/AMD64 image variant. If the registry advertises a matching manifest and client/daemon support it, Docker downloads the necessary content and stores the image according to the active image store's rules.

### 7.1. Practical scenarios

| Goal | Command or Option | What to Check |
| --- | --- | --- |
| Use default variant matching Docker Engine | `docker pull alpine:3.21` | Daemon platform, local image store, and selected tag |
| Want Linux/AMD64 | `docker pull --platform linux/amd64 alpine:3.21` | Index/manifest has `linux/amd64` |
| Want Linux/ARM64 | `docker pull --platform linux/arm64 alpine:3.21` | Index/manifest has `linux/arm64` |
| Want Linux/ARM 32-bit v7 | `docker pull --platform linux/arm/v7 IMAGE` | Publisher provides ARMv7 manifest; do not confuse with ARM64 |
| Want a fixed multi-variant release | `docker pull --platform linux/amd64 repo@sha256:<index-digest>` | Digest must point to index containing AMD64 |
| Want a specific platform manifest | `docker pull repo@sha256:<manifest-digest>` | Must be the exact manifest for the needed platform |

In the table, `<index-digest>` and `<manifest-digest>` are placeholders **that cannot be run verbatim**; replace with full registry digests after inspecting/publishing.

**Do not assume `--platform` pulls all platforms at once.** This parameter requests a single variant; storing multiple variants in the same local image store depends on Docker Engine, image store, and driver. With legacy image stores, pulling a different variant under the same tag can replace the previous local reference; avoid assuming both variants coexist without verifying.

### 7.2. Verifying the pulled image matches OS/architecture

Immediately after pulling:

```bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  docker.io/library/alpine:3.21
```

Having requested `linux/amd64`, typical output is `os=linux arch=amd64`. If ARM64 was requested and the local store holds that variant, you typically see `os=linux arch=arm64`.

However, if the image store holds **multiple platforms under the same reference**, omitting platform during inspect can leave ambiguity over which variant is being read. Check how your Docker CLI/image store selects platforms, or cross-check the manifest digest and metadata reported during pull. Never use `.Id` of one platform to draw conclusions for every platform in the index.

### 7.3. Checking recorded registry references

```bash
docker image inspect \
  --format '{{json .RepoDigests}}' \
  docker.io/library/alpine:3.21

docker image ls --digests alpine
```

`RepoDigests` lists `repository@digest` references recorded by the local store. These can include index or manifest digests depending on pull method and image store management. **Do not equate** `RepoDigests` with the image config's `.Id`.

If output shows no RepoDigest, the image is not necessarily broken: locally built images or images loaded without registry metadata can lack this field.

### 7.4. Picking the right platform does not mean it can run

`docker pull --platform linux/amd64` can succeed on an ARM64 machine: that is solely a **data download** operation. Running an AMD64 image on an ARM64 host usually requires **emulation** or another compatible execution mechanism. A valid manifest **does not create an emulator**, does not install QEMU, and does not guarantee near-native performance.

For production applications, prefer **images with native binaries for the target platform** whenever possible. Cross-architecture emulation is useful for testing or builds, yet requires evaluating compatibility, performance, stability, and operational policies.

## 8. `docker run --platform` and Compose `platform`: From Pull to Execution

### 8.1. Requesting platform when running a container

Docker CLI lets you choose a platform on `run`:

```bash
# Run only when Docker host is AMD64 or has suitable AMD64 execution support.
docker run --rm \
  --platform linux/amd64 \
  docker.io/library/alpine:3.21 \
  uname -m
```

On a native AMD64 host, `uname -m` inside the Linux container typically prints `x86_64`. This is a **brief smoke test** confirming a process can execute in that environment, not confirmation that every application binary runs successfully.

`docker run --platform` can influence finding/pulling the matching image (per pull policy) and specify the platform when creating the container. It **does not recompile binaries** from x86-64 to ARM64.

If the Engine/native runtime cannot execute the specified platform, you may hit a mismatch warning, `exec format error`, or a corresponding runtime failure. To reduce risk, run the Docker daemon's native platform first before intentionally testing another variant on a lab machine.

### 8.2. Default Docker CLI environment variable

Certain Docker CLI/Buildx operations support `DOCKER_DEFAULT_PLATFORM` as the default platform when `--platform` is omitted:

```bash
# POSIX shell example: applies to one command only without altering long-term environment.
DOCKER_DEFAULT_PLATFORM=linux/amd64 \
  docker pull alpine:3.21
```

If an ARM64 machine unexpectedly keeps pulling AMD64, inspect this environment variable and active platform options. On PowerShell, variable assignment syntax differs from POSIX shells; do not copy the line above verbatim outside a compatible shell.

In CI/CD environments, **explicitly specify `--platform`** for readability and to avoid inheriting hidden runner settings.

### 8.3. Selecting platform in Docker Compose

In `compose.yaml`, a service's `platform` property indicates the OS/architecture requested when running/pulling the image:

```yaml
services:
  api:
    image: "registry.example.com/team/api:1.8.0"
    platform: linux/amd64
    ports:
      - "127.0.0.1:8080:8080"
```

This is just a **sample configuration**, as `registry.example.com` is a hypothetical registry. In real environments, choose `platform` matching the target host, or omit it so the runtime picks automatically from the index when the image supports multiple architectures. Only set `linux/amd64` if you genuinely intend to run AMD64, especially on an ARM64 host.

Distinctions in Compose:

- `services.api.platform`: platform the **service container** will run on.
- `services.api.build.platforms`: list of platforms **when building the image**, on supporting Compose/Buildx versions.
- `services.api.build.target`: selects the **Dockerfile stage** to build, not an architecture.
- `image: repo@sha256:...`: identifies the image artifact, while platform determines the matching variant inside an index.

When using both `build` and `platform`, check Compose/Builder platform build rules to avoid conflicting settings. Do not assume a Dockerfile builds for every platform just because the service declares a `platform` field.

### 8.4. Stopping at the right layer on failure

```mermaid
flowchart TD
    Ask["Request repo:tag or repo@digest"] --> Inspect["Inspect registry index/manifest"]
    Inspect --> Available{"Matching variant exists?"}
    Available -->|No| Missing["Pull fails: no matching manifest"]
    Available -->|Yes| Pull["Pull manifest/config/layers"]
    Pull --> Runtime{"Host can execute binary?"}
    Runtime -->|No| Exec["Run fails / exec format error"]
    Runtime -->|Yes| App["Container starts"]
    App --> Ready{"Application ready?"}
    Ready -->|No| Diagnose["Check logs, health, config, dependencies"]
    Ready -->|Yes| Success["Serves workload"]
```

These steps prevent misdiagnosing the cause: a missing variant **in the registry** differs from pulling successfully yet **failing at runtime**; runtime starting differs from **the application serving properly**.

## 9. Pinning Digests: Index Digest or Manifest Digest?

### 9.1. Tags can change

Tags like `api:prod` or `alpine:3.21` are reference names. The registry can reassign the manifest/index a tag points to per release policy. Two machines pulling the same tag at different times may receive two different artifacts.

When releases require reproducibility and auditing, store the **approved repository + digest** after pushing.

### 9.2. Index digest fits a unified multi-platform release

Suppose a pipeline publishes an OCI image index containing both `linux/amd64` and `linux/arm64`. When pinning the **index** digest:

```text
registry.example.com/team/api@sha256:<index-digest>
```

Docker can select the right AMD64 or ARM64 manifest **within that fixed index** depending on the requested platform. Both hosts have different binaries/configs yet belong to the exact same published artifact set. The index digest itself does not change unless the index contents change.

Sample command format:

```bash
# Replace <index-digest> with the real 64-character hex digest from the registry.
docker pull --platform linux/amd64 \
  registry.example.com/team/api@sha256:<index-digest>
```

This is not a command to run verbatim. Confirm the index digest contains the AMD64 manifest and the registry still retains the artifact.

### 9.3. Manifest digest fits pinning one exact variant

If you pin an **AMD64 manifest** digest directly:

```text
registry.example.com/team/api@sha256:<amd64-manifest-digest>
```

You are selecting a **platform-specific** image manifest. An ARM64 host requesting the ARM64 platform cannot automatically switch to a different ARM64 manifest from that AMD64 digest alone. If a pipeline supports multiple platforms, store the relationship between the **index digest and child manifest digests**.

| What to Pin | Appropriate Reference | Consequence |
| --- | --- | --- |
| Mutable environment tag | `repo:prod` | Convenient yet mutable |
| Release with multiple platforms | `repo@sha256:INDEX` | Fixes the index and published set of manifests |
| Exact AMD64 binary/image | `repo@sha256:MANIFEST_AMD64` | AMD64 variant only; does not auto-select ARM64 |
| Image config already in local store | Image ID `sha256:CONFIG` | Cannot replace manifest/index references for pulling from a registry |

`INDEX`, `MANIFEST_AMD64`, and `CONFIG` are illustrative symbols, not valid digests.

### 9.4. Digest does not equal trust or eternal availability

A valid digest only proves **content identity** consistency by hash. It does not prove the publisher is trustworthy, free of malware, free of CVEs, or that platform metadata was configured accurately.

A registry can also purge old artifacts via retention/garbage collection. If you need to roll back by digest, verify the old digest remains retrievable, pullable, and compatible with current databases/configs.

For supply chain security, combine digest pinning with signatures/attestations, provenance, SBOMs, scanning, registry access control, and platform approval policies.

## 10. Controlled Lab: Inspect → Select → Pull → Verify

Lab objective: use a public image to compare **registry platforms** with **the pulled image's platform**. No need to push/build new images or clear Docker cache.

### 10.1. Preparation

Confirm the CLI is connected to the right Docker Engine and Buildx is available:

```bash
docker context ls
docker version
docker buildx version
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
```

Record the context, server OS/architecture, and observation timestamp. This explains why a CLI on a laptop connected to a remote engine may pick a different variant.

### 10.2. Step A — Inspect the registry image

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Record top-level `MediaType`, `Digest`, and the platforms listed under `Manifests`. Do not copy fake digests from this document.

If output lists multiple manifests, choose a platform actually present—such as `linux/amd64` if advertised by the index. If the image/tag lacks the platform you need, stop and find an image with a supported platform; `--platform` cannot invent a missing manifest.

### 10.3. Step B — Pull one verified platform

On a native AMD64 Docker daemon or when only wanting to **fetch** AMD64 for analysis:

```bash
docker pull --platform linux/amd64 \
  docker.io/library/alpine:3.21
```

If the daemon is ARM64 and you want the native ARM64 variant, change the argument to `linux/arm64`. Do not attempt pulling a platform unsupported by the registry.

**Important:** If you pull both AMD64 and ARM64 under **the same tag** in a traditional image store, the local tag reference may be replaced; record results after each pull and do not assume both variants exist simultaneously.

### 10.4. Step C — Verify the local image

```bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  docker.io/library/alpine:3.21

docker image inspect \
  --format 'tags={{json .RepoTags}} digests={{json .RepoDigests}}' \
  docker.io/library/alpine:3.21

docker image ls --digests alpine
```

Verify `os=linux` and the architecture matches your chosen platform. If mismatched, recheck CLI/daemon, local image store, tag, or platform-inspection support in your version. Compare index/manifest digests rather than comparing Image ID alone.

### 10.5. Step D — Test running if the platform is executable

When the Docker daemon runs native AMD64:

```bash
docker run --rm \
  --platform linux/amd64 \
  docker.io/library/alpine:3.21 \
  sh -c 'echo "runtime platform test"; uname -m'
```

On a native ARM64 host, use `--platform linux/arm64` instead of copying the AMD64 command unless intentionally testing emulation.

This quick check only confirms a shell process can start on that platform. It does not test all libraries, workloads, healthchecks, performance, or compatibility of a real application.

### 10.6. Step E — Compare against a release digest

If inspecting **an image published by your own team**, use the registry digest recorded by CI:

```bash
# Syntax illustration; DO NOT run with placeholder:
docker buildx imagetools inspect \
  registry.example.com/team/api@sha256:<release-index-digest>
```

Check that the index includes a manifest for the target platform, and that the variant's child manifest digest matches the approved release. If given only a single-manifest digest, verify OS/architecture before deploying.

### 10.7. Step F — Record lab results

Suggested recording table:

| Item | Value Measured in Lab |
| --- | --- |
| Docker context/daemon | Actual name and OS/architecture |
| Image repository/tag | E.g., `docker.io/library/alpine:3.21` |
| Top-level mediaType | Index or manifest |
| Top-level registry digest | SHA-256 value from imagetools |
| Platform requested on pull | E.g., `linux/amd64` |
| Child manifest digest | Digest of selected platform, if applicable |
| Local inspect OS/architecture | Output of `docker image inspect` |
| Local Image ID | Config SHA-256 |
| Container ran cleanly? | Yes/no, native/emulation condition |

**Expected takeaways:** manifest/index digests do not necessarily match Image ID; specifying `--platform` changes the fetched variant; an image index can publish multiple platforms yet not every host has a runtime capable of executing all variants.

## 11. Troubleshooting Manifest Mismatches and Container Failures

### 11.1. Distinguishing registry errors from runtime errors

| Symptom | Possible Issue | Investigation Steps |
| --- | --- | --- |
| `no matching manifest for linux/arm64 ...` | Tag/index lacks matching ARM64 variant | Run `docker buildx imagetools inspect` to check platform list, mediaType, and tag |
| `no match for platform in manifest` | Digest points to manifest/index lacking requested platform | Check if digest is an **index** or **single manifest** |
| `manifest unknown` or `manifest not found` | Wrong repository/tag/digest, artifact deleted, or registry does not serve it | Check ref name, permissions, retention, and release digest |
| `pull access denied` / `unauthorized` | Registry/repository access permissions or bad credentials | Verify registry, Docker context, account, and read permissions |
| `exec format error` on startup | Binary/entrypoint incompatible with CPU/OS or missing emulator | Read image platform, check binary, entrypoint, and runtime |
| Warning `image's platform ... does not match ... host platform` | Local image differs from daemon platform without explicit platform | Check `docker info`, `docker image inspect`, `--platform` |
| Image pulls yet process exits immediately | Missing shared library, runtime dependency, config, permissions, or binary | `docker ps -a`, `docker logs`, `docker inspect` exit code |
| AMD64 and ARM64 pull same tag yet get different Image IDs | Each platform has its own config, or tag/cache shifted | Compare **index digest** and child digests |
| ARMv7 advertised yet ARM64 missing | 32-bit ARM and ARM64 are two different platforms | Inspect actual `architecture` and `variant` |
| Windows image fails in Linux containers | Wrong OS or Windows compatibility/version mismatch | Verify Docker Engine mode, OS, and `os.version` |
| Buildx inspect shows `unknown/unknown` | Likely an attestation or metadata descriptor | Inspect `mediaType` and annotations; do not pick as CPU variant |
| `--platform` given yet no image visible after Buildx build | Output exporter/driver did not load image locally | Use `--load` where suitable or verify `--push` and image store |

One error can have multiple causes; the table gives **verification paths**, not a guarantee of a 1-to-1 error mapping.

### 11.2. Five-step diagnostic workflow

**Step 1 — Identify the ref and Docker daemon:**

```bash
docker context ls
docker version
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
```

**Step 2 — Inspect registry artifact and platform list:**

```bash
docker buildx imagetools inspect \
  docker.io/library/alpine:3.21
```

For private images, verify credentials and permissions before concluding a platform is missing.

**Step 3 — Check platform selection requests:** inspect `docker pull --platform`, `docker run --platform`, `DOCKER_DEFAULT_PLATFORM`, or `services.*.platform` in Compose. All must express the same intent as the actual target platform.

**Step 4 — Verify pulled image and application error:**

```bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  alpine:3.21

# Replace CONTAINER_NAME with actual container name/ID if present.
docker ps -a
docker logs --tail 100 CONTAINER_NAME
docker inspect --format \
  'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  CONTAINER_NAME
```

Do not run the `CONTAINER_NAME` lines without substituting a real container. If the pull failed, there is no new container/layer to inspect logs for; resolve the registry error first.

**Step 5 — Check executability:** if the image has the right manifest and config yet the process fails, evaluate CPU instruction set, runtime/emulation, OS compatibility, dynamic libraries, `ENTRYPOINT`/`CMD` path, and filesystem permissions. If running via emulator, measure performance and diagnose emulator-specific limits.

### 11.3. When tags make inspection results appear contradictory

A CI job inspects `team/api:prod` in the morning, while production pulls `team/api:prod` in the afternoon. If another pipeline updated the tag in between, the two operations **may read two different indexes**.

Fix: record the image's top-level digest after publishing and use `repository@digest` for inspecting and deploying. When multiple platforms are needed, pin the **index digest** (or record each platform's manifest digest individually) so the released artifact set does not shift when a tag moves.

### 11.4. When pull succeeds yet host remains incompatible

If an image only provides `linux/amd64` and the host is ARM64:

- **Preferred solution:** use an image with a publisher-supported `linux/arm64` build.
- **Build solution:** build and publish an ARM64 variant with Buildx, checking toolchains and dependencies.
- **Experimental solution:** configure emulation in an authorized environment and test thoroughly, accepting performance/compatibility limits.
- **Not a solution:** renaming the tag from `amd64` to `arm64`, because a tag does not translate binary bytes into another instruction set.

If the publisher only provides a Linux image while the daemon is in Windows containers mode, switch the runtime to the right container mode or pick a compatible Windows image; `--platform linux/amd64` does not turn a Windows container runtime into a Linux kernel.

## 12. Applying in CI/CD and Supply Chain Control

### 12.1. Checking platforms before release approval

A multi-architecture pipeline should follow this flow:

```mermaid
flowchart TD
    Source["Source + Dockerfile / BuildKit"] --> Build["Buildx builds linux/amd64, linux/arm64"]
    Build --> Test["Test/scan each required platform"]
    Test --> Publish["Push manifests/index to registry"]
    Publish --> Pin["Record top-level digest"]
    Pin --> Inspect["Inspect index and check mandatory platforms"]
    Inspect --> Gate{"All variants + policies pass?"}
    Gate -->|No| Fail["Block release"]
    Gate -->|Yes| Deploy["Deploy repository@index-digest"]
    Deploy --> Observe["Smoke test / healthcheck / monitoring"]
```

The goal is not merely "having two strings `linux/amd64` and `linux/arm64` in output." Verify runnable manifests for each platform, accurate digests, and build/test/scan workflows with matching evidence.

Example multi-platform Buildx publish syntax (do not run blindly, as it writes to a registry):

```bash
# Registry and repository are illustrative only.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push \
  -t registry.example.com/team/api:1.8.0 .
```

The command requires a Dockerfile, builder, and base images compatible with both platforms, plus push rights. This lesson focuses on **inspecting existing artifacts and selecting when pulling**, not configuring full cross-build infrastructure.

### 12.2. What release metadata should be stored?

| Field to Store | Meaning |
| --- | --- |
| Release repository and tag | Human-readable name, though mutable |
| Top-level image index digest | Identifies the set of manifests in a multi-platform release |
| Per-platform manifest digests | Matches exact binaries/layers for AMD64, ARM64, etc. |
| OS/architecture/variant and OS constraints | Clarifies where the image can run |
| Commit, build ID, builder/frontend, and provenance | Traces how the artifact was created |
| Tests/scans/SBOM/signatures | Quality control and supply chain evidence |
| Deployment timestamp, environment, and deployed digest | Separates intended artifact from actual running artifact |

Digest pinning detects content changes, yet an image with a valid digest can still have vulnerabilities, malicious dependencies, or come from an untrusted source. Signature verification, provenance, registry access, SBOMs, and scanners must be organized per dedicated policies.

### 12.3. Inspecting manifests alone does not prove a multi-platform build works

An OCI index can advertise a variant with accurate metadata while the binary inside has the wrong architecture, lacks runtime libraries, or crashes on startup. Therefore, beyond checking manifests, a pipeline should:

1. **Smoke test** executables on suitable native runners whenever possible.
2. Run practical tests for each critical OS/architecture.
3. Verify image entrypoint, runtime dependencies, and logs.
4. Evaluate emulation impact or fallback capabilities.
5. Ensure source commit/release metadata matches the signed and published artifact.

If only an AMD64 runner exists while releasing ARM64 too, an ARM64 runner or emulated environment may be needed for testing; **build success does not replace runtime testing**.

### 12.4. Choosing platforms by policy, not habit

Select policies per system:

- Multi-platform release for diverse hosts: pin the **index digest** and let the runtime pick a compatible manifest.
- Fixed single-architecture production: pin the index digest paired with explicit `--platform` or pin the corresponding manifest digest for easy auditing.
- Development on Apple Silicon with AMD64 CI: test both native ARM64 and the AMD64 target if deploying to AMD64 servers.
- Windows containers: beyond architecture, manage Windows base-image/host version compatibility.
- Unsupported vendor platforms: never assume an emulator solves every issue or meets production SLAs.

## 13. Applied Scenarios

### Scenario A — ARM64 laptop, AMD64 server

You run ARM64 Docker Desktop, while production uses Linux/AMD64. Index `team/api:release` contains `linux/arm64` and `linux/amd64`.

**Question:** Why can Image IDs on the two machines differ under the same tag? To verify the exact approved release, should you compare the **top-level index digest** or compare the two Image IDs? If you need to test the exact AMD64 binary on the ARM64 laptop, what condition is required besides `docker pull --platform linux/amd64`?

**Hint:** The index fixes the manifest set; Image ID hashes a platform-specific config. Running a cross-architecture image requires a native environment or suitable emulation.

### Scenario B — "no matching manifest" error

An image only publishes `linux/amd64`, yet the server runs Linux/ARM64. An operator adds `--platform linux/arm64` to the pull command and still gets an error.

**Question:** Why does adding the flag fail to create a new manifest? Which solutions are valid: finding a supported ARM64 image, building/pushing a new variant, or running the AMD64 image in a verified emulated environment?

### Scenario C — Child digest and index digest

CI stored `repo@sha256:INDEX`. An operator inspects and sees inside the index a manifest digest `M_AMD64` and a manifest digest `M_ARM64`. An ARM64 host is deployed from the INDEX reference.

**Question:** Which manifest does the ARM64 host use? If you pin `M_AMD64` directly and request `--platform linux/arm64`, what failure is likely? Why can an index digest stay identical even though Image IDs differ between the two platforms?

### Scenario D — Valid manifest yet process crashes

`docker pull --platform linux/amd64` succeeds on an ARM64 host. However, `docker run` reports `exec format error`.

**Question:** Why does a successful pull not prove runtime executability? Outline the order for inspecting manifest, binary/entrypoint, emulator/runtime, and logs before concluding the image has a bug.

### Scenario E — Image index has `unknown/unknown`

`docker buildx imagetools inspect` prints an extra `unknown/unknown` platform line with build-evidence annotations. An operator counts this line as a "third platform."

**Question:** Why is that count wrong? Which metadata should be checked to separate an attestation descriptor from a runnable manifest?

## 14. Self-Check Questions and Checklist

1. What is the fundamental difference between an **image index** and an **image manifest**?
2. What role do `os`, `architecture`, and `variant` play when Docker selects an image?
3. Why is `linux/arm/v7` not synonymous with `linux/arm64`?
4. Why can a CLI running on macOS still pull `linux/amd64` or `linux/arm64` images?
5. Which command checks platforms advertised by a registry without downloading full image layers?
6. When should you use `docker buildx imagetools inspect --raw` instead of just standard output?
7. Does `docker image inspect .Architecture` prove the registry contains every platform variant?
8. How do `docker pull --platform` and `docker run --platform` differ in intent and runtime requirements?
9. Why can `docker pull --platform linux/amd64` succeed on ARM64 while running the container still fails?
10. What confusion can `DOCKER_DEFAULT_PLATFORM` cause in CI?
11. When pinning an **index digest**, what stays fixed and what is still chosen per platform?
12. If you pin an AMD64 manifest digest, will Docker automatically pick an ARM64 manifest?
13. Why do `RepoDigests` and `Image ID` not necessarily match?
14. How does Docker Compose `platform` differ from `build.platforms` and `build.target`?
15. Which situations lead to `no matching manifest`, `manifest unknown`, or `exec format error`?
16. Why are signatures/provenance and runtime tests still necessary even after pinning digests?

### Checklist before deploying an image to the target environment

- [ ] Docker context and daemon OS/architecture have been confirmed.
- [ ] Approved image reference uses `repository@digest` rather than relying solely on mutable tags.
- [ ] Top-level media type verified as image index or manifest as intended.
- [ ] Every required OS/architecture/variant has a corresponding runnable manifest.
- [ ] Metadata/attestation descriptors are not mistaken for runnable variants.
- [ ] `--platform` or Compose `platform` matches the target runtime, if specified.
- [ ] Pulled image inspected for OS/architecture/Image ID and per-platform digest.
- [ ] Binary/entrypoint tested on a native runtime or supported emulator.
- [ ] CI holds scan results, test results, provenance, and retention/rollback procedures.
- [ ] Post-deployment smoke tests and healthchecks are in place.

**Key takeaway:** An **image index** lets a single `repository/tag` or `repository@digest` represent multiple variants; a **per-platform manifest** defines the image config and layers of one platform. Use `docker buildx imagetools inspect` to view the index, `docker pull --platform` to request a variant, then verify with `docker image inspect` and test runtime execution where applicable. Pinning an **index digest** locks the multi-platform artifact set, yet does not replace execution capability, application testing, or supply chain security.
