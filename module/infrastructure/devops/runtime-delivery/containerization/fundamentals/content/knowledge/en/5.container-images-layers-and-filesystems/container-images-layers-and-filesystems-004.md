# Relationship Between Image ID, Manifest Digest, and Layer Digest

In the **Container Image Structure, Layers, and Filesystems** chapter, this lesson explains the identifiers commonly encountered when building, storing, pushing, and pulling container images. Docker displays an `image ID`; the registry provides a digest for the manifest or image index; and each layer has its own digest. These values are related through the image structure, yet they represent distinct objects.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. In image build and distribution workflows, properly understanding these identifiers helps verify integrity, select the right multi-architecture variant, reuse layers, deploy immutable artifacts, and accurately trace running images.

## 1. Three Identifiers to Distinguish

| Identifier | Object identified | Where commonly seen | Meaning |
|---|---|---|---|
| Docker image ID | Image configuration JSON (config object) | `docker image inspect`, `IMAGE ID` column | Identifies the local image configuration, computed from the config content |
| Manifest digest | Image manifest or image index/manifest list in a registry | `RepoDigests`, `docker buildx imagetools inspect`, push output | Precisely identifies the content of the manifest or index |
| Layer digest | Data blob of a layer referenced by a manifest | Manifest descriptor, registry | Identifies the layer blob content, usually a compressed archive |

Digests typically have the form `sha256:` followed by a 64-character hex string. The prefix indicates the hash algorithm; the hex part is the hash of the bytes belonging to the identified object. A digest only carries full meaning when you know which object it applies to: config, manifest, index, or layer blob.

The most important point: the Docker image ID is typically the digest of the config JSON itself. It is neither the manifest digest nor the digest of the first layer.

## 2. OCI Image Structure

OCI (Open Container Initiative) defines the image format and how images are distributed via registries. A single-platform image typically consists of a manifest, a config object, and a list of layers. For multi-platform images, an image index (analogous to a Docker manifest list) references platform-specific manifests.

```mermaid
flowchart TB
    TAG[Tag in registry<br/>e.g. team/api:1.4]
    TAG --> IDX[Image index / manifest list<br/>index digest]
    IDX --> MAMD[Manifest linux/amd64<br/>manifest digest]
    IDX --> MARM[Manifest linux/arm64<br/>manifest digest]

    MAMD --> CFG[Image config JSON<br/>config digest = Docker image ID]
    MAMD --> L1[Layer blob 1<br/>layer digest]
    MAMD --> L2[Layer blob 2<br/>layer digest]
    MARM --> CFG2[Image config JSON<br/>config digest]
    MARM --> L3[Layer blob 1<br/>layer digest]
    MARM --> L4[Layer blob 2<br/>layer digest]
```

The diagram shows that each level can have its own digest. A tag points to an index or a manifest depending on how the image is published. An index contains a list of platform manifests; a manifest references a config and layers. Multiple manifests can share a config or layer blob if their respective contents are identical.

### 2.1. Image Manifest

A manifest describes an image for a single platform. It contains:

- `schemaVersion` and `mediaType`: the schema version and manifest document type.
- `config`: descriptor pointing to the image config JSON.
- `layers`: ordered list of descriptors, each pointing to a layer blob.

Each descriptor typically has `mediaType`, `digest`, and `size`. Registries use the digest to locate the blob and verify transferred content. An illustrative minimal manifest structure looks like:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:<config-digest>",
    "size": 7023
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:<layer-blob-digest-1>",
      "size": 2819200
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:<layer-blob-digest-2>",
      "size": 84210
    }
  ]
}
```

The values in the example only illustrate the structure. The manifest digest is computed over the exact serialized bytes of the manifest document. Changing descriptors, layer order, config digest, layer digests, media types, or JSON content can all change the manifest digest.

### 2.2. Image Config JSON

The config JSON contains the image's runtime configuration and root filesystem information. Common fields include:

- `architecture` and `os`: target CPU architecture and operating system.
- `config`: settings such as `Env`, `Entrypoint`, `Cmd`, `User`, `WorkingDir`, `ExposedPorts`, and `Labels`.
- `rootfs.diff_ids`: list of digests of the layers in uncompressed archive form.
- `history`: history of image build steps; some entries may be marked `empty_layer` and do not create a filesystem layer.

The config JSON is stored as a separate blob. The Docker image ID is computed from the content of this config JSON. Therefore, changing `Env`, `Cmd`, `User`, labels, or configuration metadata can change the image ID even when the filesystem layers remain unchanged.

Abbreviated example:

```json
{
  "architecture": "amd64",
  "os": "linux",
  "config": {
    "User": "10001",
    "WorkingDir": "/app",
    "Entrypoint": ["java", "-jar", "/app/app.jar"]
  },
  "rootfs": {
    "type": "layers",
    "diff_ids": [
      "sha256:<uncompressed-layer-diff-id-1>",
      "sha256:<uncompressed-layer-diff-id-2>"
    ]
  }
}
```

`diff_ids` are not the layer blob digests in the manifest. They are the digests of the layer archive contents after decompression, as explained below.

### 2.3. Image Index and Multi-Platform Manifests

A multi-platform image can be published under a single tag. That tag points to an image index (OCI) or manifest list (Docker) containing descriptors pointing to platform-specific manifests such as `linux/amd64` and `linux/arm64`.

When pulling a multi-platform tag, Docker selects the manifest matching the requested platform or the environment's default platform. Thus, the same tag can resolve to different manifests on two machines with different architectures. The index digest identifies the entire platform list; each branch's manifest digest identifies the image content for a specific platform.

## 3. What Is a Docker Image ID?

In Docker Engine, the image ID is the digest of the image configuration JSON. When running:

```bash
docker image inspect nginx:alpine --format '{{.Id}}'
```

Docker returns a value formatted as `sha256:...`. That value is the ID of the config object referenced by the image. The `IMAGE ID` column in `docker image ls` typically shows a truncated prefix of this ID.

The image ID is useful for identifying an image in the local image store and inspecting its image configuration. It does not necessarily match the digest of the tag in the registry. A locally built image has an image ID but may not yet have `RepoDigests`, because it has not been pushed to or pulled from a repository with a corresponding digest.

You can inspect key fields with:

```bash
docker image inspect nginx:alpine \
  --format 'ID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

`RepoDigests` lists the `repository@digest` references known to Docker Engine for that image. This field can be empty for locally built images. For multi-platform images, local repo digest values also do not replace inspecting the index and individual manifests in the registry; use a manifest inspection tool to determine clearly which level a digest belongs to.

## 4. What Does a Manifest Digest Identify?

A manifest digest is the digest of the manifest document's bytes. When a registry receives a manifest, the digest serves as the immutable content identifier for that manifest. If a tag is moved to a new manifest, the tag keeps its name, while the digest changes.

For multi-platform images, distinguish between:

- **Index digest:** the digest of the index document listing manifests for multiple platforms.
- **Platform manifest digest:** the digest of a specific manifest, such as `linux/amd64` or `linux/arm64`.

If you only add a new platform to the index, the index digest changes because the index content changed; the manifests for older platforms keep their original digests if their contents did not change. If you modify a layer in the `linux/amd64` image, that branch's manifest changes; the index also updates its corresponding descriptor, so the index digest changes as well.

A manifest digest can be used as an immutable reference to pull or deploy an image:

```bash
docker pull registry.example.com/team/api@sha256:<manifest-or-index-digest>
```

If the digest points to a platform manifest, it specifies content for that exact platform. If the digest points to an index, Docker can select the child manifest matching the platform. When you need to deploy precisely one platform, identify the target platform explicitly and use that platform manifest's digest.

## 5. Layer Digest and DiffID

Images are typically composed of multiple layers. A distributed layer is usually an archive containing filesystem changes, compressed with gzip, zstd, or another format supported by the media type. The manifest holds descriptors containing the digests of the layer blobs stored in the registry.

### 5.1. Layer Digest

A layer digest is the digest of the distributed layer blob itself, usually the compressed archive bytes. It is placed in `layers[].digest` in the manifest. If the same layer blob is referenced by multiple images, a registry or content store can reuse that blob by digest, avoiding storing or transferring duplicate content.

Layer digests depend on exact bytes. If the same uncompressed archive content is recompressed with a different algorithm or parameter, the blob bytes may change and the layer digest changes too, even though the unpacked filesystem content is equivalent.

### 5.2. DiffID

A DiffID is the digest of the layer archive in uncompressed form. DiffIDs are stored in order inside `rootfs.diff_ids` in the image config. DiffID describes the layer content after decompression; the layer digest in the manifest describes the compressed distributed blob.

Example:

| Identifier | Data hashed | Location |
|---|---|---|
| Layer digest | Compressed layer blob or blob per declared media type | `manifest.layers[].digest` |
| DiffID | Layer tar archive after decompression | `config.rootfs.diff_ids[]` |

If only the compression changes while the uncompressed archive bytes stay identical, the layer digest can change while the DiffID stays the same. This explains why you cannot compare a layer digest and a DiffID as if they were the same value.

Docker also uses the concept of ChainID to identify a sequence of layers applied in order. A ChainID is derived cumulatively from DiffIDs in sequence; it reflects a root filesystem chain rather than the digest of a single layer blob. In day-to-day operations, learners mainly need to distinguish layer digests and DiffIDs first; ChainID is an additional detail when diving deeper into storage drivers and image stores.

## 6. Relationships Among Identifiers

The linkage chain can be visualized as follows:

```mermaid
flowchart TD
    T[Tag: team/api:1.4]
    T --> I[Image index digest<br/>if multi-platform]
    I --> M[Platform manifest digest]
    M --> C[Config descriptor digest<br/>Docker image ID]
    M --> B1[Layer descriptor digest 1]
    M --> B2[Layer descriptor digest 2]
    C --> D1[DiffID 1<br/>uncompressed archive]
    C --> D2[DiffID 2<br/>uncompressed archive]
```

These relationships help interpret outputs from various tools:

1. A tag is a mutable reference name in a registry.
2. An index or manifest digest identifies the published image descriptor document.
3. A manifest contains descriptors for the config and each layer.
4. The config descriptor digest is the Docker image ID in Docker's image representation.
5. The config stores the list of DiffIDs of the uncompressed layers; they differ from layer blob digests in the manifest.

If runtime configuration changes while the filesystem stays the same, the config digest and image ID change; the manifest also changes because the config descriptor changed, while the layer digests may remain unchanged. If the bytes of a layer change, the layer digest and manifest digest change; the config digest also changes if the uncompressed layer's DiffID changes. If only blob compression changes, layer digests and manifest digests change while DiffIDs and config digests remain the same.

## 7. Tags and Digests in a Registry

Tags like `latest`, `1.4`, or `stable` are readable names for referencing images. Tags can be updated to point to a new manifest or index. Consequently, re-pulling the same tag at two different times does not guarantee receiving the same image bytes.

A digest is a content-based identifier. When referencing `repository@sha256:...`, you ask the registry for the exact object with that digest. If the bytes change, the digest no longer matches. Digests help lock artifacts across testing, release, and deployment stages.

Illustrative difference:

```text
registry.example.com/team/api:1.4
    ^ tag can be updated

registry.example.com/team/api@sha256:abcdef...
    ^ reference by digest of the registry object
```

A digest ensures content consistency against the chosen digest; it does not by itself prove who created the image or whether the image is safe. To verify origin, combine image signing, trust policies, provenance, SBOMs, and registry access controls.

## 8. Hands-On Practice: Observing IDs and Digests

### 8.1. Building a Local Image and Viewing the Image ID

Create a simple Dockerfile:

```dockerfile
FROM alpine:3.20
RUN apk add --no-cache curl
CMD ["sh"]
```

Build the image:

```bash
docker build -t sample-tools:1.0 .
```

View the ID and layer DiffIDs reported by Docker:

```bash
docker image inspect sample-tools:1.0 \
  --format 'ID={{.Id}}'

docker image inspect sample-tools:1.0 \
  --format 'DiffIDs={{json .RootFS.Layers}}'
```

`ID` is the config digest; `RootFS.Layers` is the ordered list of DiffIDs of the filesystem layers. An unpushed local image may not yet have a repository digest.

### 8.2. Pushing the Image and Viewing the Manifest Digest

Log into an appropriate registry, tag the image, and push:

```bash
docker tag sample-tools:1.0 registry.example.com/team/sample-tools:1.0
docker push registry.example.com/team/sample-tools:1.0
```

Push output typically displays the digest of the published manifest. You can inspect the tag on the registry using Buildx:

```bash
docker buildx imagetools inspect registry.example.com/team/sample-tools:1.0
```

For multi-platform images, output shows the index digest and child manifests per platform. For single-platform images, output shows the manifest referenced by the tag. Read the media type and platform list to tell whether the digest you are viewing belongs to an index or a manifest.

### 8.3. Comparing Image ID and Repository Digest

Pull the image from the registry and inspect its metadata:

```bash
docker pull registry.example.com/team/sample-tools:1.0

docker image inspect registry.example.com/team/sample-tools:1.0 \
  --format 'ID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

`ID` is the config digest. `RepoDigests` holds the `repository@digest` references recorded by the engine. The two values can differ because they identify two different object types. To determine the index digest and per-platform manifest digests, run `docker buildx imagetools inspect` against the registry.

### 8.4. Pulling by Digest

Once you identify the digest to deploy, pull by digest instead of tag:

```bash
docker pull registry.example.com/team/sample-tools@sha256:<digest>
```

In pipelines, record the repository, digest, platform, and build timestamp so artifacts remain traceable. If the digest is a multi-platform index, the engine selects the manifest matching the platform; if the digest is a platform manifest, it specifies content for that platform.

## 9. Why Can Layers Be Reused?

Registries and image stores use content addressing: blobs are stored and looked up by content digest. If two images reference the same layer blob digest, the system can reuse the blob instead of downloading or storing two copies. This is one reason images are structured as layers.

For example, two images sharing the same Alpine base layer and library installation layer can share those blobs, then add separate application layers on top. When pulling the second image onto a host that already has the shared layers, Docker only needs to download the missing blobs.

Layer reuse depends on exact blob digests and media type compatibility. Two layers producing similar filesystems with different archive bytes still have different digests and will not be recognized as the same blob. Conversely, identical digests represent identical byte contents under that digest algorithm, not merely two directory trees that look alike.

Layer order also matters. Each layer records changes relative to the preceding filesystem state; when applied, layers combine into the final root filesystem. Therefore, the same set of layers in a different order can produce a different resulting filesystem and a different manifest.

## 10. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Image ID is the manifest digest | Docker image ID is the config JSON digest; manifest digest identifies the manifest document |
| Layer digest is the DiffID | Layer digest usually hashes the compressed blob; DiffID hashes the uncompressed layer archive |
| A tag always points to one unique image | A tag can point to a multi-platform index or a manifest and can be updated |
| Every digest targets one platform | An index digest can represent a list of manifests for multiple platforms; a child manifest digest represents one specific platform |
| Two images with identical layers always share the same image ID | Different runtime configurations or metadata can produce different config digests and image IDs |
| A digest proves an image is trustworthy | A digest identifies content; origin and trust require signatures, provenance, and separate policies |
| `docker image inspect .Id` shows the registry tag digest | `.Id` is the config digest; use `RepoDigests` and registry inspection tools to check published digests |

## 11. Applying in CI/CD and Operations

In pipelines, tags remain convenient for humans and release workflows, while production deployments should record digests so all environments receive the exact same artifact. A reference workflow:

1. Build the image from controlled source code and dependencies.
2. Apply readable tags, such as commit SHA or release version.
3. Push the image to the registry and capture the digest returned by the registry.
4. Verify the index and per-platform manifests if building multi-architecture images.
5. Scan for vulnerabilities, generate SBOMs and provenance, and sign the image per organizational policy.
6. Deploy using the approved `repository@digest`.
7. Record the running digest to support rollbacks and incident investigation.

Deployment reference example:

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<approved-digest>
    ports:
      - "8080:8080"
```

In real configurations, replace the placeholder with a verified digest. When releasing a new version, the pipeline produces a new digest and updates deployment configuration in a controlled manner. Rollback can revert to the previous digest, provided the image and related dependencies remain retained in the registry.

Pinning a digest ensures artifact reproducibility, though it does not automatically resolve database schema compatibility, runtime configuration, secrets, or persistent data issues. Those still require dedicated release and rollback strategies.

## 12. Conclusion

Docker image ID, manifest digest, and layer digest describe three distinct object levels in image structure. The Docker image ID is the digest of the config JSON; the manifest digest is the digest of the manifest or index document in a registry; and the layer digest is the digest of a layer blob referenced by a manifest. The config also stores DiffIDs, which are digests of decompressed layer archives, so DiffIDs are not identical to distributed blob layer digests.

Understanding the relationships among tags, indexes, manifests, configs, layer digests, and DiffIDs helps you read Docker/OCI tool output accurately, identify multi-platform images, leverage layer caching, pin artifacts by digest, and accurately trace deployed images throughout the container lifecycle.
