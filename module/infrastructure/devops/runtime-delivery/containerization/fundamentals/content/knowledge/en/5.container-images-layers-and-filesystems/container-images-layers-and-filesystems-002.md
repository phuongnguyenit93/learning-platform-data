# Distinguishing Image Manifests from Image Indexes for Multiple Platforms

A container image can be released for multiple CPU architectures under the same name and tag, such as `my-app:1.4` working on both `linux/amd64` and `linux/arm64`. To achieve this, a registry typically stores an **image index** (which Docker calls a manifest list) pointing to multiple separate **image manifests**, each describing the image for a specific platform.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how images package applications via layers, how runtimes create containers, and how images are distributed across different deployment environments. Understanding manifests and indexes clearly helps you select the right image per platform, verify content pushed to a registry, avoid architecture mismatch errors, and manage digests when releasing multi-platform images.

## 1. Why Distinguish Between a Manifest and an Index?

A container image is not just a single tar file. An image is described by metadata and filesystem layers. Registries store these objects as content-addressed blobs and manifests. Clients use the manifest to determine which configuration the image includes and which layers must be downloaded.

A standard image manifest describes one image for a single platform. For example, `my-app:1.4` for `linux/amd64` may contain its own set of layers and configuration, while the `linux/arm64` variant may have a different set of layers built for ARM64 CPUs.

If you publish two images under two different tags, users have to know which tag to pick. An image index solves this by grouping references to multiple platform manifests into a single top-level object. One tag can point to the index, allowing clients to choose the manifest matching the platform they are running on.

```mermaid
flowchart TD
    T[Tag: my-app:1.4] --> I[Image index / Docker manifest list]
    I -->|linux/amd64| MA[Manifest for amd64]
    I -->|linux/arm64| MB[Manifest for arm64]
    I -->|linux/arm/v7| MC[Manifest for ARM v7]
    MA --> CA[Config amd64]
    MA --> LA[Layers amd64]
    MB --> CB[Config arm64]
    MB --> LB[Layers arm64]
    MC --> CC[Config arm/v7]
    MC --> LC[Layers arm/v7]
```

Key takeaways:

- An **image manifest** describes the contents of one specific image: its config and list of layers.
- An **image index** describes a set of descriptors, typically pointing to manifests corresponding to different platforms.
- A **tag** is a mutable reference name in a registry; for multi-platform images, the tag usually points to an index.

## 2. What Is an Image Manifest?

An image manifest is a JSON document describing how components are assembled to form an image. According to the OCI Image Specification, a manifest typically contains the following main fields:

| Field | Role |
|---|---|
| `schemaVersion` | Version of the manifest structure; commonly `2` today |
| `mediaType` | Content type of the manifest, e.g., OCI image manifest |
| `config` | Descriptor pointing to the image configuration blob |
| `layers` | List of descriptors pointing to filesystem layers |
| `annotations` | Optional additional metadata |
| `subject` | Link to another object in supported cases, such as a related artifact |

A minimal OCI manifest looks like this illustrative example:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:111111...",
    "size": 7023
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:222222...",
      "size": 2810923
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:333333...",
      "size": 184032
    }
  ]
}
```

The digests and sizes in the example are placeholder data. In a real registry, each descriptor holds the digest of the corresponding content and the blob size in bytes. The client uses this information to fetch the right blob and verify the received content.

### 2.1. How Do Config and Layers Differ?

The `config` field points to the image configuration. The config contains metadata such as OS, CPU architecture, default environment variables, working directory, user, command, entrypoint, build history, and other configuration details. The `layers` field points to the filesystem layers that make up the image's content.

For example, the config of a Linux image might contain:

```json
{
  "architecture": "amd64",
  "os": "linux",
  "config": {
    "Entrypoint": ["/app/server"],
    "Env": ["APP_ENV=production"]
  },
  "rootfs": {
    "type": "layers",
    "diff_ids": ["sha256:aaaa...", "sha256:bbbb..."]
  }
}
```

Here, `architecture` and `os` belong to the config blob. The top-level OCI image manifest structure itself primarily points to `config` and `layers`; it does not carry a `platform` field the way an image index descriptor does.

Layers are typically packaged filesystem changesets. When the runtime prepares the root filesystem, layers are combined in order along with a writable layer for the container. The manifest describes which layers belong to the image; it does not embed the full layer data inside the JSON.

### 2.2. Manifest Media Types

Common media types include:

| Media type | Meaning |
|---|---|
| `application/vnd.oci.image.manifest.v1+json` | OCI image manifest |
| `application/vnd.oci.image.config.v1+json` | OCI image configuration |
| `application/vnd.oci.image.layer.v1.tar+gzip` | Gzip-compressed OCI tar layer |
| `application/vnd.oci.image.layer.v1.tar` | Uncompressed OCI tar layer |
| `application/vnd.docker.distribution.manifest.v2+json` | Docker schema 2 image manifest |
| `application/vnd.docker.container.image.v1+json` | Docker image configuration |
| `application/vnd.docker.image.rootfs.diff.tar.gzip` | Gzip-compressed Docker tar layer |

The media type indicates the structure and how to interpret the content. OCI and Docker schema 2 share many similarities, though their media types differ. Both the tooling and the registry must support the content types being exchanged.

## 3. What Is an Image Index?

An OCI image index is a top-level JSON object containing a list of descriptors referencing image manifests or other suitable image objects. In multi-platform scenarios, each descriptor usually includes a `platform` field describing the OS, architecture, and related attributes.

An example OCI image index might look like:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:aaaaaaaa...",
      "size": 1432,
      "platform": {
        "architecture": "amd64",
        "os": "linux"
      }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:bbbbbbbb...",
      "size": 1436,
      "platform": {
        "architecture": "arm64",
        "os": "linux",
        "variant": "v8"
      }
    }
  ]
}
```

The index does not directly list every layer of every architecture. It points to the respective manifests; each manifest in turn points to its own config and layers. Thus, the index enables clients to discover available image variants without downloading all image contents.

### 3.1. Docker Manifest List

Docker uses the term **manifest list** for a structure analogous to the OCI image index. A Docker schema 2 manifest list has the media type:

```text
application/vnd.docker.distribution.manifest.list.v2+json
```

An OCI image index has the media type:

```text
application/vnd.oci.image.index.v1+json
```

Both structures serve a similar purpose: holding a list of descriptors to select the image matching a platform. Tools commonly refer to an image published via an index or manifest list as a "multi-platform image."

### 3.2. The `platform` Field in Descriptors

A descriptor in an index can contain the following attributes:

| Attribute | Examples | Meaning |
|---|---|---|
| `os` | `linux`, `windows` | Target operating system |
| `architecture` | `amd64`, `arm64`, `386`, `arm` | Target CPU architecture |
| `variant` | `v6`, `v7`, `v8` | Variant of certain architectures, commonly seen with ARM |
| `os.version` | Windows version value | Specific OS version when disambiguation is needed |
| `os.features` | List of features | Required OS features, e.g., certain Windows requirements |

Architecture names in image metadata typically follow conventions like `amd64` and `arm64`, corresponding to common names like x86-64 and AArch64. Do not assume every architecture string matches the OS display name or hardware CPU branding.

Descriptors can also contain annotations and other metadata. Platform metadata helps the client choose the appropriate variant; the config contents of the child manifest must still be consistent with the advertised platform.

## 4. Platform-Based Image Selection Flow

Suppose a registry has the tag `registry.example.com/team/api:1.4` pointing to an image index with two variants:

- `linux/amd64` with manifest digest `sha256:aaaa...`.
- `linux/arm64` with manifest digest `sha256:bbbb...`.

When a Linux AMD64 machine pulls this tag, the general flow is:

1. Docker Engine or the image service component requests the manifest referenced by the tag from the registry.
2. The registry returns the image index or Docker manifest list.
3. The client reads the list of descriptors and platform metadata.
4. The client selects the descriptor matching the target platform, typically obtained from the daemon host or the `--platform` option.
5. The client requests the child manifest by the selected descriptor's digest.
6. The child manifest provides the config and layer descriptors.
7. The client downloads the required blobs, verifies their digests, and stores the image in the content store.

An ARM64 machine follows the exact same process but selects the `linux/arm64` manifest. The same tag can therefore deliver different image contents depending on the platform, while users continue referencing a single unified image name.

```mermaid
sequenceDiagram
    participant User as User
    participant Engine as Docker Engine
    participant Registry as Registry
    User->>Engine: docker pull team/api:1.4
    Engine->>Registry: Request manifest by tag
    Registry-->>Engine: Image index / manifest list
    Note over Engine: Select descriptor for target OS/Arch
    Engine->>Registry: Request child manifest by digest
    Registry-->>Engine: Image manifest for selected platform
    Engine->>Registry: Download config and layer blobs
    Registry-->>Engine: Blob contents
    Note over Engine: Verify digests and store image
    Engine-->>User: Pull complete
```

If the user specifies a platform with `--platform`, the Engine selects the variant according to that request rather than defaulting to the server's platform. The requested platform must exist in the index and be runnable in the current environment. If no matching descriptor exists, the pull may fail or return a warning depending on the tool and configuration.

## 5. Tags, Manifest Digests, Index Digests, and Image IDs

When working with registries, it is critical to distinguish tag names from different types of digests. This is essential for production deployments, caching, and software supply chain control.

| Identifier | References | Characteristics |
|---|---|---|
| Tag, e.g., `api:1.4` | A tagged registry object, which may be a manifest or an index | Can be updated to point to different content |
| Index digest | JSON content of an image index / manifest list | Content-immutable; identifies the set of platform variants |
| Manifest digest | JSON content of a single-platform manifest | Precisely identifies the config and layer descriptors of that variant |
| Config digest / local image ID in many tools | Image configuration blob | Not identical to manifest digest or index digest |
| Layer digest | Blob of a single layer | Identifies the corresponding layer content |

A multi-platform tag usually points to an index. When pulling the tag on AMD64, the Engine downloads the AMD64 child manifest; when pulling the same tag on ARM64, the Engine downloads the ARM64 child manifest. The index digest stays the same across both pulls if the tag has not changed, but the selected manifest digest differs.

Pinning an image by its index digest fixes the published set of variants. Pinning by a manifest digest fixes a single specific platform variant. In multi-platform deployment workflows, explicitly decide whether to lock the entire index or a single architecture-specific image manifest.

Docker image IDs are typically derived from the digest of the config blob. Therefore, the image ID shown by `docker image inspect` does not necessarily match the manifest digest used by the registry to distribute the image. Do not compare these two values as if they represent the same object.

## 6. Inspecting Manifests and Indexes with Docker Tooling

Several useful commands let you inspect image structures in a registry as well as images pulled locally.

### 6.1. Viewing a Manifest List or Image Index from a Registry

With Docker Buildx:

```bash
docker buildx imagetools inspect nginx:latest
```

This command displays registry image information, including the digest, media type, and list of platforms when the tag points to an index/manifest list. Exact output depends on the image, registry, and Buildx version.

To view the raw JSON content:

```bash
docker buildx imagetools inspect --raw nginx:latest
```

If the output has a `manifests` field where each element contains `platform`, the inspected object is an image index or manifest list. If the output has `config` and `layers` at the top level, it is typically a single-platform image manifest.

Some environments also provide:

```bash
docker manifest inspect nginx:latest
```

This command can also display manifests or manifest lists, though support and formatting depend on the Docker CLI version. For modern workflows using Buildx, `docker buildx imagetools inspect` is usually the clearest choice for inspecting registry images.

### 6.2. Checking Locally Pulled Images

Pull the image for the default platform:

```bash
docker pull nginx:latest
```

Specify a platform:

```bash
docker pull --platform linux/arm64 nginx:latest
```

Inspect metadata of the locally stored image:

```bash
docker image inspect nginx:latest
```

Extract only the OS and architecture:

```bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' nginx:latest
```

The output might be `linux/amd64` or `linux/arm64` depending on the pulled variant. Local `inspect` commands usually show metadata for the specific image stored on the daemon, not the full platform list of the index on the registry.

### 6.3. Checking Tags and Digests

When reproducibility of a release is needed, record the digest from registry inspection or pull metadata. Example reference format:

```text
nginx@sha256:<index-digest>
```

Or a platform manifest digest:

```text
nginx@sha256:<platform-manifest-digest>
```

The strings above are placeholders. Always copy the actual digest from the registry for the specific image being deployed. Never fabricate a digest and never substitute an image ID when the goal is to lock registry content.

## 7. Building and Pushing Multi-Platform Images

To release an image supporting multiple architectures, use Docker Buildx and declare the platform list in a single build. Example:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.4 \
  --push .
```

This command instructs the builder to build both variants and push the results to the registry. The registry receives the platform manifests along with the image index/manifest list referenced by tag `1.4`. You must log into the registry and configure an appropriate builder before running this.

### 7.1. Why Does Buildx Need an Appropriate Builder?

Buildx uses BuildKit to perform builds. Depending on the environment, a builder can support multiple architectures via:

- A build machine with native CPUs for the target architectures.
- QEMU user-mode emulation configured for other architectures.
- A remote builder with native workers for each architecture.

Emulation makes building convenient, though it can be slower or hit limitations with certain workloads. For frequent production builds, builders with native workers for the target architectures often deliver better performance and reliability.

### 7.2. Verifying Results After Pushing

After building and pushing, inspect the tag on the registry:

```bash
docker buildx imagetools inspect registry.example.com/team/api:1.4
```

The output should list the expected platforms, such as `linux/amd64` and `linux/arm64`. If only one platform appears, check your build command, builder configuration, BuildKit logs, and push results.

You can test pulling each platform individually on suitable hosts:

```bash
docker pull --platform linux/amd64 registry.example.com/team/api:1.4
docker pull --platform linux/arm64 registry.example.com/team/api:1.4
```

On a host that does not run the requested architecture natively, pulling may succeed, but running the container requires emulation support or an appropriate host. A successful pull alone does not prove that the binaries inside the image can execute on the current hardware.

## 8. Common Issues When Working with Multi-Platform Images

| Symptom | Possible cause | Resolution |
|---|---|---|
| `no matching manifest for ...` | Index lacks a descriptor for the requested OS/architecture | Check platform list with `imagetools inspect`; build and push the missing variant |
| `exec format error` when running container | Binary or image incompatible with CPU architecture, or missing emulation | Check `.Os`, `.Architecture`, binaries inside image, and host platform |
| Pulling the tag on two machines yields different results | Tag points to a multi-platform index and each machine selects a different manifest | Compare index digest and per-platform manifest digests |
| `imagetools inspect` shows only one platform | Tag may point to a single manifest or an index containing only one descriptor | Check build/push output and raw manifest contents |
| ARM64 image runs on AMD64 but slowly | Running under QEMU emulation or a compatibility layer | Use a native image for the host or deploy on ARM64 workers |
| Digest does not match local image ID | Comparing manifest/index digest against config digest | Distinguish which object type each digest identifies |
| Registry rejects media type | Registry or client does not support the pushed manifest/index format | Check OCI/Docker schema compatibility and registry configuration |

When diagnosing, first determine whether the tag points to a manifest or an index. Next, inspect the descriptors, platform fields, manifest digests, configs, and layers. This helps separate missing-variant issues from binary build errors and registry compatibility problems.

## 9. Best Practices for Releasing Multi-Platform Images

- Build and test every target platform; do not rely solely on a successful build on a developer workstation.
- Use base images that fully support all target architectures you plan to release.
- Ensure binaries, native libraries, and packages are installed for the correct target architecture.
- Inspect the image index after pushing to confirm all descriptors are present.
- Use digests when immutable deployments and exact traceability of released content are required.
- Do not assume a tag always points to an index; a tag may point directly to a single-platform manifest.
- Verify that your registry and CI/CD tools support the OCI or Docker manifest list media types used by your release pipeline.
- Track OS, architecture, and variant in your build/test matrix to catch missing variants early.
- For Windows containers, also verify `os.version` and host-to-image compatibility requirements.

A multi-platform image does not guarantee that an application automatically works across every architecture. Manifests and indexes only describe, link, and publish the built variants; binary quality, libraries, and application behavior still need to be tested on each target platform.

## 10. Key Takeaways

- An image manifest describes a single image via a config descriptor and layer descriptors.
- An image index (OCI) or manifest list (Docker) contains descriptors pointing to multiple platform manifests.
- Platform metadata usually lives in the index's descriptors; each child manifest's config also describes the image's OS and architecture.
- Clients select the matching manifest based on host platform or the `--platform` flag.
- The same multi-platform tag can download different manifests on AMD64 and ARM64.
- Tags are mutable; index digests, manifest digests, config digests, and layer digests identify distinct object types.
- `docker buildx imagetools inspect` inspects images on a registry; `docker image inspect` examines metadata of locally pulled images.
- Buildx can build and push multiple platforms in one run, creating an index/manifest list for the registry to distribute.

By distinguishing single-platform manifests from multi-platform indexes, operators can release one shared tag across multiple architectures, verify the right variant, and pin exact image contents in deployment workflows.
