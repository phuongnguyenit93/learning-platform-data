# Images Consist of Configuration, a Manifest, and Filesystem Layers

A container image is the artifact used to create a container. When an image is distributed through a registry, it is not a single executable file: the image is described by a manifest, the manifest references a configuration and filesystem layers, and each component is identified by a digest and described by a descriptor. When the runtime creates a container, it combines the image's layers into a readable filesystem and then adds a separate writable layer for the running container.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Understanding image structure helps learners know exactly what an image contains, why one image can share layers with another, how registries distribute content, and why data written inside a container can be lost when the container is removed.

## 1. An Image Is an Immutable Content Graph

An image is typically identified by a repository and a tag, such as **orders-api:1.4.2**. Tags make it convenient for humans to select a version, but they can be updated to point to different content. To identify an image precisely, the OCI ecosystem uses a digest computed from the content's bytes, usually with SHA-256.

Structurally, a simple single-platform image contains:

- **Manifest:** a document describing the image and listing its required components.
- **Config blob:** a JSON document containing default configuration for creating a container and metadata about the root filesystem.
- **Layer blobs:** filesystem packages representing changes to the directory tree across each layer.

The manifest does not necessarily contain the raw bytes of the config and layers directly. Instead, it contains descriptors pointing to that content via media type, digest, and size. The config also contains a list of DiffID values corresponding to the unpacked tar layers. Because references are digest-based, an image can be viewed as an interconnected content graph.

Conceptual diagram:

~~~text
Image reference
repository:tag or repository@digest
              |
              v
        Image manifest
          /        \
         v          v
   Config blob   Layer descriptors
                    |
              +-----+-----+
              |     |     |
              v     v     v
           Layer 1 Layer 2 Layer 3
              |
       Filesystem changes
~~~

For multi-platform images, a reference may point to an **image index** instead of a single-platform manifest. The index contains descriptors for multiple child manifests, such as Linux/amd64 and Linux/arm64. The client selects the manifest matching the target platform and then downloads the config and layers referenced by that manifest.

## 2. How Does a Manifest Describe an Image?

A manifest is a JSON document that connects the config and layers into a complete image. An OCI image manifest typically has the following primary fields:

| Field | Role |
|---|---|
| **schemaVersion** | Version of the manifest structure |
| **mediaType** | Document type of the manifest |
| **config** | Descriptor of the config blob |
| **layers** | List of descriptors for the filesystem layers |
| **annotations** | Optional additional key/value metadata |

Abbreviated example of an OCI image manifest:

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:111111...",
    "size": 702
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:222222...",
      "size": 2810041
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:333333...",
      "size": 154832
    }
  ]
}
~~~

The digests in the example are illustrative values only. In a real manifest, the digest must match the bytes of each blob, and the size must match the described byte count.

The manifest preserves layer order. This order matters because the final filesystem is constructed by applying changes sequentially. If a later layer adds, replaces, or deletes a path, the resulting filesystem differs from simply extracting each layer independently.

The **config** field points to the config blob; **layers** points to the filesystem blobs. Descriptors let the client know in advance which content needs to be downloaded, which media type to decode, and what size to expect. A registry can store blobs shared across multiple manifests, avoiding transferring the same layer multiple times.

## 3. What Information Does the Config Blob Contain?

The config blob is a JSON document containing metadata and defaults used by the container runtime or container creation tool. An OCI image config typically includes:

- **architecture** and **os:** the CPU architecture and operating system the image was built for.
- **created:** the timestamp when the image was created, if present.
- **author:** author information, if provided.
- **config:** default settings for the process and runtime environment.
- **rootfs:** the filesystem type and the list of DiffIDs of the unpacked layers.
- **history:** the history of image build steps, which may include entries that did not create a filesystem layer.

Illustrative config excerpt:

~~~json
{
  "architecture": "amd64",
  "os": "linux",
  "config": {
    "User": "10001",
    "WorkingDir": "/app",
    "Entrypoint": ["java", "-jar"],
    "Cmd": ["/app/service.jar"],
    "Env": ["APP_MODE=production"],
    "ExposedPorts": {
      "8080/tcp": {}
    },
    "Labels": {
      "org.opencontainers.image.title": "orders-api"
    }
  },
  "rootfs": {
    "type": "layers",
    "diff_ids": [
      "sha256:aaaaaa...",
      "sha256:bbbbbb..."
    ]
  }
}
~~~

The values in the example only illustrate the representation. Some fields may be omitted if the image does not declare them.

The fields inside the `config` section are typically used as follows:

| Field | Meaning when creating a container |
|---|---|
| **User** | Default user or UID/GID to run the process |
| **WorkingDir** | Working directory of the process |
| **Entrypoint** | Main program or command to launch |
| **Cmd** | Default command or arguments combined with Entrypoint according to engine rules |
| **Env** | Default environment variables |
| **ExposedPorts** | Metadata declaring ports the application is expected to use |
| **Volumes** | Metadata declaring paths expected to be mount points |
| **Labels** | Key/value metadata for tools and operators to identify the image |

The config describes image defaults. When creating a container, users can override some values using CLI options or platform configuration. For example, a user option can change the process user, an environment option can add environment variables, and a command option can replace the default command.

Declaring **ExposedPorts** does not automatically publish ports to the host. Publishing must be configured when creating the container or in the orchestration platform. Similarly, **Volumes** metadata does not hold user data; actual mounts and storage locations are decided at runtime.

## 4. Root Filesystem and Layers

An image's filesystem is the result of sequentially applying changes from its layers. Each layer is typically stored as an archive containing files, directories, metadata, and deletion records according to the layer format's conventions.

For example, a Dockerfile might build an image through these steps:

~~~dockerfile
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y ca-certificates
WORKDIR /app
COPY service.jar /app/service.jar
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

The filesystem changes can be visualized as follows:

| Step | Main change | Result in image |
|---|---|---|
| Base image | Provides system directories and files | Base layer |
| Package installation | Adds binaries, libraries, and package metadata | Layer containing changes from the install command |
| WORKDIR | Sets working directory metadata | Usually does not create a separate filesystem layer |
| COPY | Adds `service.jar` to `/app` | Layer containing the application |
| ENTRYPOINT | Sets the default command | Image configuration metadata, not a filesystem layer |

Not every instruction in a Dockerfile creates a filesystem layer. Instructions that modify the filesystem, such as `RUN`, `COPY`, and `ADD`, typically create a layer or change the filesystem snapshot. Configuration instructions such as `WORKDIR`, `ENV`, `USER`, `EXPOSE`, `ENTRYPOINT`, and `CMD` typically update metadata/config. Modern build tools may optimize representation and caching, but the key boundary remains filesystem changes versus configuration metadata.

Image layers are generally treated as immutable after building. When creating a new image from a base image, old layers can be referenced again, while new layers only describe the delta. This is why images can share base content across multiple versions.

## 5. How Layers Represent Adding, Replacing, and Deleting Files

A layer is not a full copy of the entire filesystem at every step. A layer only needs to contain the changes it contributes to the resulting filesystem. When layers are applied in order, the runtime or snapshotter constructs the final directory tree.

Three common cases:

1. **Adding a file:** the new layer contains the path and content of the new file.
2. **Replacing a file:** the new layer contains the new version of the path; when layers are merged, the new version obscures the old content.
3. **Deleting a file:** the new layer must represent the deletion so that content in a lower layer no longer appears in the resulting filesystem.

For tar layers following OCI conventions, deletion can be represented using a **whiteout file**. A whiteout is a special entry indicating that a path in a lower layer must be hidden or removed when the layers are merged. It is not a normal application file that appears in the final filesystem.

Conceptual example:

~~~text
Base layer:
  /app/config.yml
  /app/old.log

Next layer:
  /app/config.yml        (new version)
  /app/.wh.old.log       (whiteout deleting old.log)

Merged filesystem:
  /app/config.yml        (new version)
~~~

OCI defines whiteout rules for deleting files and directories. When extracting or creating layers, tools must follow this convention so different implementations construct the same resulting filesystem.

## 6. How Do DiffID and Layer Digest Differ?

An important distinction when reading image metadata is the difference between a layer blob's digest and its **DiffID**:

- **Digest in the manifest:** identifies the bytes of the distributed blob, typically a compressed tar archive. If the same layer is compressed differently, the compressed bytes may differ and the digest will differ as well.
- **DiffID in the config:** identifies the tar content of the layer after decompression. DiffID reflects filesystem changes in uncompressed form.

Example:

~~~text
Manifest descriptor:
  mediaType: application/vnd.oci.image.layer.v1.tar+gzip
  digest: sha256:<digest-of-compressed-blob>
  size: <compressed-size>

Image config rootfs:
  diff_ids:
    - sha256:<digest-of-uncompressed-tar>
~~~

These two digests can differ because they are computed over different bytes. When downloading a layer, the client verifies the blob digest against the manifest descriptor. When processing unpacked content, tools can verify the DiffID against the uncompressed tar. You must not compare a compressed archive's digest with a DiffID and conclude that the layer is invalid.

This distinction also explains why changing the compression algorithm or compression level can change the blob digest even though the unpacked filesystem changes remain identical.

## 7. Image Index and Multi-Platform Images

An image can support multiple CPU architectures and operating systems. Instead of packing every filesystem into one manifest, OCI uses an image index to list platform-specific manifests.

Abbreviated example:

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:amd64...",
      "size": 1200,
      "platform": {
        "os": "linux",
        "architecture": "amd64"
      }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:arm64...",
      "size": 1200,
      "platform": {
        "os": "linux",
        "architecture": "arm64"
      }
    }
  ]
}
~~~

When a client pulls an image by an index's tag or digest, it selects the descriptor matching the target runtime platform. The client then fetches the child manifest, config, and layers for that platform. If the index has no compatible descriptor, the engine may report an error that no matching manifest was found.

Therefore, the same tag can resolve to different manifests and layers on `amd64` and `arm64` machines. To inspect or release a multi-platform image, verify that the index includes all target platforms and that all child manifests contain valid content.

## 8. How Are Layers Merged Into a Filesystem at Runtime?

The container runtime must present the process with a filesystem that looks like a single unified directory tree. On Linux, a common implementation is a union filesystem such as OverlayFS or an equivalent snapshotter.

With OverlayFS, the components can be pictured as:

- **Lower layers:** the read-only image layers, stacked in order.
- **Upper layer:** the writable layer dedicated to the container.
- **Work directory:** a directory supporting OverlayFS's internal operations.
- **Merged view:** the unified directory tree seen by the container process.

Diagram:

~~~text
               Container process
                       |
                       v
               Merged filesystem
                       |
            +----------+----------+
            |                     |
            v                     v
       Upper layer           Lower layers
       (read/write)          (image, read-only)
            |                     |
            +----------+----------+
                       |
                  Work directory
~~~

When a process reads a file, the merged filesystem looks up content in the upper layer first and then in the lower layers according to the driver's rules. When a process writes to a file that resides in a lower layer, OverlayFS can perform a **copy-up**: copying the file to the upper layer and applying the modification there. The original image layer remains unmodified.

When deleting a path from a lower layer, the upper layer can create a whiteout to hide that path in the merged view. When creating a new directory or file, the new content is written to the upper layer.

Containers created from the same image can share the read-only lower layers while each having its own upper layer. Consequently, filesystem changes in one container do not automatically appear in another.

Not every container engine or operating system uses OverlayFS. Windows containers and other runtimes may use different storage mechanisms. The general concept remains that the image provides shared content layers while each container maintains separate writable state according to the engine's implementation.

## 9. Writable Layers, Volumes, and Persistent Data

The writable layer belongs to the container's lifecycle. When a container is removed, changes that existed only in that writable layer are typically discarded. Creating a new container from the same image yields the image's original filesystem without automatically restoring changes written in the old container.

Example:

~~~bash
docker run --name demo alpine:3.20 sh -c "echo hello > /tmp/message.txt"
docker rm demo
docker run --rm alpine:3.20 cat /tmp/message.txt
~~~

In the example, the file is written to the first container's writable layer. After the container is removed, the second container is created from a fresh image instance and does not have that file. The final command will report that the file is not found.

If data needs to survive container removal or replacement, place it on a volume or bind mount:

~~~bash
docker volume create app-data
docker run --rm -v app-data:/data alpine:3.20 sh -c "echo hello > /data/message.txt"
docker run --rm -v app-data:/data alpine:3.20 cat /data/message.txt
~~~

Here, the file resides in a volume with a lifecycle independent of the container. Volumes must be backed up, permissioned, and capacity-managed according to application requirements. Bind mounts are suitable when you need to attach a specific path from the host, though permissions and filesystem differences between host and container require attention.

Do not use the writable layer to store databases, user uploads, or long-lived data. Beyond the risk of data loss when removing a container, heavy write operations can increase copy-up overhead and make state management unpredictable.

## 10. Layer Cache and Its Impact on the Build Process

A build engine can reuse a layer or cache record if the inputs to a build step have not changed. Caching reduces build times and avoids transferring layers that are already present. However, a change in one step can invalidate cache reuse for that step and subsequent dependent steps.

Dockerfile example:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY dependencies/ /app/dependencies/
COPY service.jar /app/service.jar
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

If dependencies change infrequently while application files change often, placing dependency steps before the application copy step helps reuse the cache. Copying the entire source code before installing dependencies causes a small source change to invalidate the dependency installation cache.

Useful principles:

- Place less frequently changing steps before frequently changing steps.
- Separate dependencies from application code when the build process allows.
- Use base images with explicit versions and update them in a controlled manner.
- Do not include temporary files, secrets, or unnecessary content in the build context.
- Use `.dockerignore` to exclude directories and files that do not need to be sent to the build engine.
- Measure build times and image sizes to verify whether changes produce actual improvements.

Caching is a build-tool optimization; do not mistake cached builds for proof that an image has been tested or is secure. Images still require dependency checks, vulnerability scanning, configuration review, and provenance verification before release.

## 11. Inspecting Image Structure with Tools

The Docker CLI provides several commands to inspect images and metadata:

~~~bash
docker pull alpine:3.20
docker image inspect alpine:3.20
docker image history alpine:3.20
docker image ls --digests
~~~

- **docker image inspect** displays the ID, architecture, operating system, default configuration, tags, and related digests.
- **docker image history** shows the history of build steps recorded in the image metadata. Some entries may not create a filesystem layer.
- **docker image ls --digests** shows the digests recorded by the engine for images in the local store.

With OCI tools, you can export or inspect manifests, configs, and layers to observe the structure directly. When using **skopeo inspect** or **crane manifest**, remember that the output may reflect the manifest returned by the registry for the requested platform or reference.

Example using Skopeo to inspect metadata from a registry:

~~~bash
skopeo inspect docker://docker.io/library/alpine:3.20
~~~

To view the raw manifest:

~~~bash
skopeo inspect --raw docker://docker.io/library/alpine:3.20
~~~

Different tools and versions may format metadata differently. When exact verification is required, record the manifest digest and inspect the referenced descriptors and config blob.

## 12. Common Pitfalls When Reading or Building Images

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| Unusually large image | Build tools, package caches, or temporary files included in the image | Inspect history, layer sizes, and build context |
| Changing one file rebuilds many steps | Instruction order invalidates cache | Separate dependencies and application code; review cache keys |
| Container does not run the expected command | `Entrypoint`, `Cmd`, `User`, or `WorkingDir` differs from expectations | Check config using `inspect` |
| Image fails to run on target host | Missing manifest for target architecture or operating system | Inspect image index and platform |
| Deleted files still inflate image size | Files added in an earlier layer and deleted in a later layer | Avoid putting unnecessary files in early layers; use multi-stage builds |
| Data disappears after replacing container | Data lived only in the writable layer | Use a volume or bind mount |
| Digest changes after rebuilding | Manifest, config, or layer bytes changed | Compare inputs, timestamps, dependencies, compression, and build process |
| Image pulls cleanly but runtime fails | Metadata or binaries incompatible with runtime environment | Check config, architecture, libraries, and process logs |

One note on image optimization: deleting files in a layer after they were written in a previous layer does not necessarily reduce total image size, because the bytes of the previous layer still exist. To reduce size, avoid writing unnecessary files into persisted layers or use multi-stage builds to copy only the final artifacts into the runtime image.

## 13. Checklist for Inspecting and Evaluating an Image

When accepting an image for deployment, verify:

- Repository, tag, and digest identify the exact intended image.
- The manifest has a valid media type and references the required config and layers.
- The image index contains manifests for all target platforms if it is a multi-platform image.
- Descriptors have digests and sizes matching the blob contents.
- The config declares the correct OS, architecture, `User`, `WorkingDir`, `Entrypoint`, `Cmd`, and `Env`.
- Rootfs DiffIDs match the unpacked layer contents per specification.
- Layers do not contain secrets, user data, or unnecessary build files.
- File additions, replacements, and deletions produce the expected final filesystem.
- Data requiring persistence is mounted via an appropriate volume or storage.
- The image can be traced, scanned, and updated following the release process.

## Conclusion

A container image is a collection of content linked together by manifests and descriptors. The manifest references a config blob along with filesystem layers; the config describes the platform, rootfs, and container creation defaults. Layers record filesystem changes and can add, replace, or delete paths using whiteout conventions. At runtime, the runtime merges the read-only layers with a container-specific writable layer. Understanding the differences among manifest digests, blob digests, DiffIDs, configs, and writable layers helps development teams build lean images, distribute them accurately, and manage container data across its proper lifecycle.
