# OCI Image Specification and Image Exchange Structure

The OCI Image Specification defines how a container image is represented: which objects make up an image, how those objects reference each other, how the target operating system and architecture are described, and how content is identified by digest. Because of this common structure, build tools, registries, and runtimes from multiple vendors can exchange images in a uniform format.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, we learn how images, layers, and runtimes package and isolate applications, while practicing distributing and running images and managing networking, storage, resources, security, and deployment lifecycles. OCI is a vital foundation for this workflow: it helps identify the exact software package built and handed off across environments.

## 1. What Does OCI Standardize?

The Open Container Initiative (OCI) maintains a set of container-related specifications. Three common specifications cover distinct scopes:

| Specification | Scope | Question Answered |
|---|---|---|
| OCI Image Specification | Image structure and contents | How is an image represented using manifests, configs, and layers? |
| OCI Distribution Specification | Exchanging images and artifacts via registries | How do clients push, pull, and fetch content by tag or digest? |
| OCI Runtime Specification | Container execution configuration and lifecycle | How does a runtime accept a root filesystem and process config to create a container? |

The three specifications connect within the deployment pipeline without replacing one another. The Image Specification describes the content format. The Distribution Specification describes the protocol for distributing that content through a registry. The Runtime Specification describes how to launch the execution environment after the image is fetched and prepared.

For example, a build tool creates an OCI-compatible image; a registry stores and distributes the image blobs; a runtime unpacks layers into a root filesystem, sets up the run environment, and launches the process. A tool may support multiple formats or protocols, so OCI should not be equated with a single container product.

## 2. An OCI Image Is a Graph of Content-Addressed Objects

An OCI image is not necessarily a single file containing the entire application. It is a collection of objects linked together by descriptors. The main objects include:

- **Image index:** optional, commonly used to group multiple image manifests by platform such as Linux/amd64, Linux/arm64, or Windows/amd64.
- **Image manifest:** describes a specific image, pointing to the image configuration and list of layers.
- **Image configuration:** contains target OS, architecture, default runtime configuration, and the list of root filesystem DiffIDs.
- **Filesystem layers:** filesystem changes packaged as archives, optionally compressed.
- **Descriptor:** describes how to retrieve an object, including media type, digest, and size; depending on context, it may also contain platform, annotations, or related fields.

Objects are linked together via digests. Because a digest is computed from an object's raw bytes, an object can be identified and integrity-checked independently of filename or storage location. This is the content-addressable storage model.

### 2.1. Descriptor: Link to Content

A descriptor is the fundamental reference structure in the Image Specification. A typical descriptor has these fields:

| Field | Meaning |
|---|---|
| **mediaType** | Content type and format of the referenced object |
| **digest** | Content identifier, typically using SHA-256 |
| **size** | Size of the object in bytes |
| **urls** | Alternative URLs for downloading the content, if provided |
| **annotations** | Key-value metadata attached to the descriptor |
| **platform** | OS, architecture, and platform details; typically appears in descriptors within an index |
| **artifactType** | Hint indicating artifact type in relevant scenarios |

Simplified descriptor example:

~~~json
{
  "mediaType": "application/vnd.oci.image.config.v1+json",
  "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "size": 702
}
~~~

The digest in the example is an illustrative value and does not point to a real config blob. In a real image, the digest must match the exact bytes of the downloaded object; the size must also match the byte count received. Clients can use both pieces of information to detect missing or altered content.

**mediaType** is also important. It tells the client what structure to use to interpret the received bytes. A JSON manifest, a JSON config, and a tar layer are different kinds of content even though all are referenced via descriptors.

### 2.2. Image Manifest: Describing One Image for One Platform

The image manifest is the central hub of a specific image. A manifest typically contains **schemaVersion**, **mediaType**, the config descriptor, the list of layer descriptors, and optionally annotations or a subject.

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "size": 702
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "size": 2819201
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
      "size": 184320
    }
  ]
}
~~~

The digests in this example are illustrative placeholders, not pullable content. The manifest specifies:

- Which config blob supplies the image's metadata and default configuration.
- Which layers compose the filesystem.
- The media type and size of each blob.

The **layers** list is ordered from the base layer to the top layer for application. Runtimes or unpacking tools use this order to construct the final filesystem. The manifest does not embed the full bytes of the config or layers directly; it references those blobs via descriptors.

The **subject** field can link a manifest to another object, such as the image an associated artifact describes. **annotations** provide extended metadata. These fields are useful in artifact, signature, or SBOM ecosystems, though you should not assume the manifest itself contains all identity verification or trust policy mechanisms.

### 2.3. Image Configuration: Metadata and Default Runtime Settings

The config blob is a JSON document describing the properties of the image. Common fields include:

- **created** and **author**: creation timestamp and author information if supplied.
- **architecture**, **os**, **os.version**, **os.features**, and **variant**: target platform of the image.
- **config**: default settings such as **User**, **Env**, **Entrypoint**, **Cmd**, **WorkingDir**, **ExposedPorts**, **Volumes**, **Labels**, and **StopSignal**.
- **rootfs**: filesystem type and list of **diff_ids** corresponding to the unpacked layers.
- **history**: build history entries; some history entries may not add a filesystem layer.

The config blob is not the configuration file of a running container. It describes defaults packaged into the image. When creating a container, the deployer or platform can pass environment variables, override commands, attach volumes, pick a user, or apply other runtime options per policy.

Simplified default configuration example:

~~~json
{
  "architecture": "amd64",
  "os": "linux",
  "config": {
    "User": "10001",
    "WorkingDir": "/app",
    "Entrypoint": ["java", "-jar"],
    "Cmd": ["/app/service.jar"],
    "Env": ["APP_PROFILE=production"],
    "Labels": {
      "org.opencontainers.image.title": "orders-service"
    }
  },
  "rootfs": {
    "type": "layers",
    "diff_ids": [
      "sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
      "sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
    ]
  }
}
~~~

The digest values in the example only illustrate the relationship between the config and layers. The number of DiffIDs in **rootfs.diff_ids** matches the number of layers described in the manifest.

### 2.4. Filesystem Layers and the Difference Between Digest and DiffID

A layer is a set of filesystem changes, typically represented as a tar archive. A layer can be uncompressed tar or compressed using a format permitted by the media type, such as gzip or zstd.

There are two digests to distinguish:

| Value | Computed Over What Content? | Located Where? |
|---|---|---|
| Layer descriptor digest | Bytes of the stored/transferred layer blob, including compression if compressed | Manifest |
| DiffID | Bytes of the uncompressed tar stream | Config, inside **rootfs.diff_ids** |

Because the descriptor digest is computed over the transferred blob while the DiffID is computed over the uncompressed tar stream, the two values can differ even though they represent the same filesystem change. If a layer is uncompressed, the blob bytes and tar stream may match, so the digest can equal the DiffID.

This distinction is helpful when troubleshooting image pull errors. A compressed blob may download successfully with a valid digest yet still need decompression, DiffID verification, and application in the exact order. Compatible clients must understand the media type to decode the layer appropriately.

Layers also need to represent file deletions or hiding lower-layer contents. OCI uses whiteout conventions in archives—for instance, a file like **.wh.filename** marks a lower-layer path as deleted; **.wh..wh..opq** marks the current directory as opaque, meaning it does not inherit child entries from lower layers under whiteout rules. As a result, a layer only needs to describe changes rather than repackaging the entire filesystem after every step.

## 3. Image Index and Multi-Platform Images

An image index is a JSON document pointing to one or more manifests. Each descriptor in the **manifests** list can carry platform information such as **os**, **architecture**, **variant**, and related properties.

When a tag represents a multi-platform image, the registry can return an index instead of a single manifest. The client reads the manifest list, chooses the descriptor matching the target host, and downloads the corresponding manifest and blobs. For example, the same image name can hold both Linux/amd64 and Linux/arm64 builds.

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:1111111111111111111111111111111111111111111111111111111111111111",
      "size": 920,
      "platform": {
        "architecture": "amd64",
        "os": "linux"
      }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:2222222222222222222222222222222222222222222222222222222222222222",
      "size": 920,
      "platform": {
        "architecture": "arm64",
        "os": "linux",
        "variant": "v8"
      }
    }
  ]
}
~~~

The digests and sizes in the example are illustrative values. An image index does not necessarily contain multiple platforms; it can also be used to group manifests in other ways allowed by the format. If no manifest matches the running platform, the client may report an error or require the operator to specify another platform.

Do not look solely at a tag and conclude every host will run the exact same manifest. With multi-platform images, the tag may point to a shared index, while the actual manifest and layers selected depend on the target platform. When tracing deployments, record both the index digest and the selected platform manifest digest.

## 4. OCI Image Layout: Directory Structure on the Filesystem

The OCI Image Layout defines how to store an image or image index inside a directory. The basic structure consists of:

~~~text
orders-image/
├── oci-layout
├── index.json
└── blobs/
    └── sha256/
        ├── <digest-of-index-or-manifest>
        ├── <digest-of-config>
        ├── <digest-layer-1>
        └── <digest-layer-2>
~~~

- **oci-layout** is a JSON file identifying the layout and layout version.
- **index.json** is the layout entry point, containing an image index and relevant descriptors.
- **blobs/<algorithm>/<encoded>** holds the raw bytes of each digest-identified object. For SHA-256, the directory is typically **blobs/sha256/**.

Example content of **oci-layout**:

~~~json
{
  "imageLayoutVersion": "1.0.0"
}
~~~

**index.json** has a structure similar to an image index. It can reference manifests, indexes, or appropriate root objects. Because blobs are stored by digest, they can be shared when multiple descriptors reference identical content. An OCI layout can be archived for transfer between machines or saved as a build artifact.

Distinguish an OCI Image Layout from an arbitrary directory containing a Dockerfile, JAR file, and config files. The layout is an OCI-compliant content store with an entry point, descriptors, and blobs organized by digest. It also differs from a tool's proprietary archive format if that archive does not conform to the OCI layout.

## 5. Exchanging Images via Registries

The Image Specification defines the content exchanged; the OCI Distribution Specification defines the operations for exchanging it with a registry. Registries generally store manifests/indexes and blobs, allowing clients to look up images by repository along with tag or digest.

In the distribution protocol, clients typically perform these steps:

1. Access the registry endpoint and handle authentication if required by the registry.
2. Request the manifest by tag or digest while sending the list of media types the client supports.
3. If an image index is returned, select the manifest matching the target OS and architecture.
4. Read the config and layer descriptors, then fetch each blob by digest.
5. Verify the size and digest of received content before using it.
6. Unpack layers according to their media types, verify DiffIDs while applying them, and construct the root filesystem in the proper order.

When pushing, the client follows the reverse process: prepare the manifest and blobs, check which blobs already exist in the repository, upload missing blobs, and publish the manifest under a tag or digest. This organization allows multiple images to share layers without re-uploading identical content within the supported registry scope.

### 5.1. Tags and Digests in Registries

A tag is a human-readable name managed by the registry, such as **orders:2.3.0**. Tags can be updated to point to a different manifest or index. A digest is a content-based identifier of a manifest or index. When deploying exact tested content is critical, pin by digest.

A generalized pull flow over Registry HTTP API V2 may include:

- Fetch the manifest at a path formatted like **/v2/<repository>/manifests/<reference>**, where reference is a tag or digest.
- Send an appropriate **Accept** header so the registry chooses to return an OCI image manifest, OCI image index, or another compatible media type.
- Fetch the config and layers at a path formatted like **/v2/<repository>/blobs/<digest>**.

When pushing, clients can check blobs via HEAD, initiate an upload, send data in one or more chunks, complete the upload with a digest, and finally PUT the manifest under a tag or digest. Details of requests, responses, upload sessions, and authentication belong to the Distribution Specification. Do not build a custom registry client assuming every registry accepts the same non-standard variations.

### 5.2. Media Types and Compatibility

Media types help clients and registries identify document or blob types. Common OCI media types include:

| Object | Media Type |
|---|---|
| Image manifest | application/vnd.oci.image.manifest.v1+json |
| Image index | application/vnd.oci.image.index.v1+json |
| Image config | application/vnd.oci.image.config.v1+json |
| Uncompressed tar layer | application/vnd.oci.image.layer.v1.tar |
| Gzip tar layer | application/vnd.oci.image.layer.v1.tar+gzip |
| Zstd tar layer | application/vnd.oci.image.layer.v1.tar+zstd |

Some ecosystems also support Docker-format-compatible media types. Tools may convert or select media types based on registry and client capabilities. When moving images across systems, verify both the manifest/index types and layer types supported by the target tooling; two tools both saying they "support container images" does not guarantee every media type, artifact, or extension is supported identically.

## 6. Tracing an Image from Build to Runtime

Suppose a development team builds the **orders** service for both Linux/amd64 and Linux/arm64. The generalized workflow is:

~~~mermaid
flowchart TD
    A[Build application artifact] --> B[Create filesystem layers]
    B --> C[Create image config and manifest per platform]
    C --> D[Create multi-platform image index]
    D --> E[Push index, manifests, and blobs to registry]
    E --> F[Host pulls image by tag or digest]
    F --> G{Select manifest by platform}
    G --> H[Download config and layers]
    H --> I[Verify digest, size, and DiffID]
    I --> J[Build root filesystem]
    J --> K[Runtime applies config and starts container]
~~~

In this example, the service tag can point to an index. An amd64 host selects the amd64 manifest; an arm64 host selects the arm64 manifest. Each manifest references its corresponding config and layers. The runtime then uses the root filesystem contents and deployment configuration to create the container.

This path highlights the distinct role of each layer:

- Build tools create the image objects.
- The Image Specification governs how objects are represented and linked.
- The Distribution Specification governs how registries and clients exchange objects.
- The runtime uses the filesystem and config to launch the process in an isolated environment.

## 7. Inspecting and Working with OCI Images

Common tools can be used to inspect manifests and move images between registries and OCI layouts. The commands below are illustrative; replace registry, repository, tag, and paths for your actual environment.

~~~bash
# View manifests/platforms represented by an image tag
docker buildx imagetools inspect registry.example.com/team/orders:2.3.0

# View the raw JSON manifest or index
docker buildx imagetools inspect --raw registry.example.com/team/orders:2.3.0

# Use Skopeo to read the raw manifest from a registry
skopeo inspect --raw docker://registry.example.com/team/orders:2.3.0

# Copy an image from a registry to an OCI Image Layout
skopeo copy docker://registry.example.com/team/orders:2.3.0 oci:/tmp/orders-layout:2.3.0
~~~

Raw inspect output helps identify media types and manifest/index structure. When exporting to an OCI layout, you can check that the target directory contains **oci-layout**, **index.json**, and blobs organized by digest. Display tools may format data in their own way; when investigating compatibility, examine both media types and digests rather than relying solely on the image name.

A useful pre-release verification checklist:

1. Identify the tag and digest of the index or manifest after pushing.
2. Inspect the published platform list and confirm the target platform is present.
3. Read the manifest to check config descriptor, layer descriptors, media types, and sizes.
4. Ensure target clients can download and decode the layer types.
5. Pull the image by digest in a staging/test environment and verify the application starts properly.
6. Record the digest and build metadata with the release for traceability or rollback.

## 8. Integrity, Authenticity, and Supply Chain

Digests detect when received bytes do not match the descriptor. They provide content integrity: if a blob changes, the recomputed digest differs. However, a digest alone does not prove who built the image, whether the image is safe, or whether it was approved by a trusted organization.

Authenticity and trust policies require additional mechanisms such as signatures, publisher identity, provenance verification, SBOMs, and admission or deployment policies. These details can be distributed as related artifacts and linked to images via corresponding mechanisms in the OCI ecosystem. Verify signatures and provenance according to organizational policy; merely succeeding on a pull or matching a digest does not substitute for that step.

When handling images in CI/CD, you should:

- Pin base images and deployment images by digest where exact reproducibility is needed.
- Retain build details, commits, tool versions, and dependencies.
- Scan images and store scan results keyed to the specific digest.
- Publish SBOMs or provenance tied to the exact image digest.
- Protect registry credentials and restrict push/pull permissions per repository.
- Avoid baking secrets into image layers or metadata; supply secrets at runtime via appropriate management mechanisms.

## 9. Common Misconceptions

**"The OCI Image Specification is the registry protocol."** The Image Specification describes content structure. The Distribution Specification describes how content is exchanged via registries.

**"An image always has exactly one manifest."** An image can be referenced via an image index containing multiple manifests, commonly to support multiple platforms.

**"A tag is an immutable identifier."** A tag is a registry-managed reference name and can be updated. The digest is the content-based identifier.

**"A layer's digest always equals its DiffID."** The descriptor digest is computed over the stored/transferred blob; the DiffID is computed over the uncompressed tar stream. For compressed layers, the two values typically differ.

**"The config blob is the complete config of a running container."** The config describes metadata and image defaults. The runtime also receives deployment configuration such as mounts, networking, resource limits, overridden environment variables, and security options.

**"A valid digest means the image is trustworthy."** A digest verifies that content matches an identifier. Verifying publisher origin and trustworthiness requires signatures, provenance, and dedicated control policies.

**"OCI compatibility means every tool supports every feature."** Tools may support different versions, media types, or extensions. Verify real compatibility across the build, registry, copy, and runtime path.

## 10. Applying This to Deployment Workflows

When designing containerization workflows, treat an OCI image as a release package with clear structure and identification. Build tools create manifests, configs, layers, and optionally multi-platform indexes. Registries distribute those objects via compatible protocols. Target hosts select the right manifest, download and verify blobs, assemble the root filesystem, and hand off to the runtime to launch containers.

A traceable pipeline should record the human-readable tag, the index or manifest digest, the selected platform manifest digest, commit/build metadata, inspection/scan results, and deployment configuration. Recording these allows teams to know exactly what content is running, spot differences across environments, and roll back to a known release when needed.

Understanding OCI structure enables operators to diagnose pull failures, platform mismatches, media type issues, and digest verification errors systematically. More importantly, teams can move images across different tools and registries while preserving consistent content identity, laying the groundwork for secure, repeatable container deployments.
