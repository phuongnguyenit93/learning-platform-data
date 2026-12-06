# Whiteouts and Why Deleting Files Does Not Remove Data from Earlier Layers

In the **Container Image Structure, Layers, and Filesystems** chapter, a whiteout is the mechanism used to represent deleting a path from an image's merged filesystem. This mechanism explains why a file deleted during an image build can still consume disk space and remain present inside an earlier layer's data.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on how filesystem layers combine, how whiteouts represent deletion operations, and how to avoid introducing excess data or secrets into images.

After this lesson, learners can:

- Explain how an image is assembled from filesystem layers.
- Describe whiteout files and opaque whiteouts in the OCI layer format.
- Explain why a delete command in a new layer does not erase bytes stored in an old layer.
- Distinguish deleting a file from an earlier layer versus creating and deleting a file in the same build step.
- Recognize the risk of leaking secrets and inflating image size due to layer history.
- Choose Dockerfile structure, multi-stage builds, and build secrets to produce lean and secure images.

## 1. Why Do Images Have Multiple Layers?

A container image is typically composed of multiple immutable filesystem layers. Each layer holds the filesystem changes produced in a build step or inherited from a base image. When the runtime uses an image, layers are stacked in order to construct a unified filesystem seen by the container process.

For example, an image might have a conceptual structure like:

1. A base layer providing system libraries and utilities.
2. A subsequent layer installing the required runtime or packages.
3. Another layer copying application code into the image.
4. A final layer adding deployment configuration or assets.

Underlying layers stay unchanged when new layers are added on top. This organization enables reusing layers across images, leveraging build caches, and transferring only needed layers when pushing or pulling images.

~~~mermaid
flowchart TB
    L4["Layer 4: application configuration"]
    L3["Layer 3: application code"]
    L2["Layer 2: libraries and dependencies"]
    L1["Layer 1: base image"]
    FS["Merged filesystem visible at runtime"]
    L4 --> FS
    L3 --> FS
    L2 --> FS
    L1 --> FS
~~~

The merged filesystem reflects the outcome after layers are applied in sequence. A file present in a lower layer can be obscured or removed from the merged view by an upper layer. That does not mean the data in the lower layer was altered.

## 2. The Problem When Deleting a File from an Earlier Layer

Suppose a Dockerfile has two steps:

~~~dockerfile
FROM alpine:3.20
RUN echo "credential=example" > /tmp/build-secret.txt
RUN rm /tmp/build-secret.txt
~~~

After the first build step, the new layer contains **/tmp/build-secret.txt**. The second step produces a subsequent layer in which that path has been deleted from the visible filesystem.

The image is built by combining the first and second layers. The first layer remains immutable image data. The second layer must record that the path from the lower layer is no longer visible. When applying the layers, the runtime or image-processing tool uses the deletion metadata to construct a merged filesystem without that file.

Consequently, there are two distinct outcomes:

- **Merged filesystem:** the running container process does not see **/tmp/build-secret.txt**.
- **Image data:** the file's contents can still exist inside the first layer's blob and be distributed along with the image.

The **rm** command alters the filesystem state of the current step. It does not rewrite an immutable layer created earlier. This is why an image can remain large even after files have been deleted from the final filesystem.

## 3. What Is a Whiteout?

A **whiteout** is a marker inside a layer indicating that a path from a lower layer must be hidden or removed from the merged filesystem. In the tar-based OCI layer format, a whiteout is represented by a marker file whose name begins with the **.wh.** prefix.

If a lower layer contains the file:

~~~text
/etc/app/legacy.conf
~~~

The upper layer can contain a whiteout:

~~~text
/etc/app/.wh.legacy.conf
~~~

When the upper layer is applied, the whiteout indicates that the **legacy.conf** entry from the lower layer must be omitted from the merged filesystem view. The whiteout marker itself does not appear as a normal file in the container's final filesystem.

A whiteout is typically stored as an empty file inside an OCI layer archive. This is a layer-format convention; the underlying storage mechanism of a snapshotter or filesystem driver may use a different internal representation.

### Example Before and After Applying a Whiteout

Suppose layer 1 contains:

~~~text
etc/
└── app/
    ├── default.conf
    └── legacy.conf
~~~

Layer 2 contains:

~~~text
etc/
└── app/
    ├── .wh.legacy.conf
    └── override.conf
~~~

After applying layer 2, the merged filesystem sees:

~~~text
etc/
└── app/
    ├── default.conf
    └── override.conf
~~~

The **legacy.conf** file is no longer visible. However, the bytes of **legacy.conf** can still sit inside layer 1's blob. Whiteouts only govern how layers are merged; they do not modify layers that have already been created.

## 4. File Whiteouts and Directory Opaque Whiteouts

Two cases must be distinguished when an upper layer removes content from lower layers.

### Whiteout for a Single Path

A whiteout named **.wh.<filename>** sits in the same directory as the path to hide. For example:

~~~text
Lower layer:
opt/app/cache.db

Upper layer:
opt/app/.wh.cache.db
~~~

When the upper layer is applied, **cache.db** from the lower layer is hidden in the merged filesystem. Other files in **opt/app** are preserved if they do not have matching whiteout markers.

### Opaque Whiteout for Directory Contents

A directory may need to hide all entries inherited from lower layers. OCI uses the special name **.wh..wh..opq** inside that directory to indicate an opaque directory.

For example, the lower layer has:

~~~text
var/cache/
├── index.bin
└── old/
    └── entry.dat
~~~

The upper layer has:

~~~text
var/cache/
├── .wh..wh..opq
└── fresh.bin
~~~

After applying the upper layer, contents from lower layers inside **var/cache** are obscured; the merged filesystem sees only **fresh.bin** inside that directory. Files in other directories not marked opaque continue merging normally.

| Marker | Scope of impact | Result in merged filesystem |
|---|---|---|
| **.wh.filename** | A single path named `filename` in the same directory | Hides the matching path from lower layers |
| **.wh..wh..opq** | Inherited entries inside the directory containing the marker | Excludes contents of that directory from lower layers |

An opaque whiteout does not mean deleting the entire directory across every layer. It turns the directory in the current layer into a fresh starting point, inheriting no entries from the same-named directory in lower layers. New entries in the current layer still appear.

## 5. OCI Whiteouts and Filesystem Driver Implementation

The OCI image specification describes whiteouts at the layer archive level. When applying a layer, extraction tools or snapshotters must recognize whiteout markers to process deletions before presenting the merged filesystem.

On Linux, OverlayFS is a common mechanism for merging layer directories:

- **lowerdir** holds the read-only underlying layers.
- **upperdir** holds changes for the topmost layer.
- **merged** is the unified filesystem view used by processes.
- **workdir** is the workspace used by OverlayFS for internal operations.

In OverlayFS, a whiteout may be represented by a character device with major/minor numbers `0/0` in the upper layer. An opaque directory may be represented by an extended attribute, typically **trusted.overlay.opaque** or a configured equivalent. Conversion tools between OCI layers and OverlayFS handle these representation differences.

~~~mermaid
flowchart TB
    subgraph STACK["Overlay filesystem"]
        U["upperdir: new changes and whiteouts"]
        L2["lowerdir: layer 2"]
        L1["lowerdir: layer 1"]
        M["merged: merged filesystem"]
        U --> M
        L2 --> M
        L1 --> M
    end
    P["Container process"] --> M
~~~

Do not assume every runtime, snapshotter, or filesystem driver stores whiteouts as visible **.wh.** files on the host. The **.wh.** naming is an OCI tar-layer convention; an active storage backend may translate it into metadata or another whiteout representation.

What remains consistent across implementations is the semantics: a new layer can cause a lower-layer path to disappear from the merged filesystem while the lower layer's content remains immutable.

## 6. Creating and Deleting in the Same Layer vs. Deleting in a Later Layer

Layer boundaries are crucial when writing Dockerfiles. If a file is created in one build step and deleted in a subsequent step, the file already exists in the earlier layer. The later step requires a whiteout to hide it, and the old data stays in the image.

Conversely, if the file is created and deleted within the same **RUN** step, the final snapshot of that step usually does not contain the file. There is no lower-layer file to hide, so the resulting layer needs no whiteout for that file.

Two ways of writing this:

~~~dockerfile
# Approach A: create and delete in two different layers
FROM alpine:3.20
RUN dd if=/dev/urandom of=/payload.bin bs=1M count=16
RUN rm /payload.bin
~~~

~~~dockerfile
# Approach B: create and delete in the same layer
FROM alpine:3.20
RUN dd if=/dev/urandom of=/payload.bin bs=1M count=16 && rm /payload.bin
~~~

In approach A, the first layer holds 16 MiB of random data. The second layer holds the deletion delta, yet the first layer is retained. In approach B, the file no longer exists when the `RUN` step snapshot completes, so that data is typically omitted from the final image's resulting layer.

The example uses **/dev/urandom** to produce incompressible data so size differences are easy to observe. Actual results depend on the builder, cache, image format, and size reporting; compare history and image sizes rather than relying on a fixed number.

### Hands-On Lab Comparing Both Approaches

In a practice directory, create two Dockerfiles:

**Dockerfile.split**

~~~dockerfile
FROM alpine:3.20
RUN dd if=/dev/urandom of=/payload.bin bs=1M count=16
RUN rm /payload.bin
~~~

**Dockerfile.single**

~~~dockerfile
FROM alpine:3.20
RUN dd if=/dev/urandom of=/payload.bin bs=1M count=16 && rm /payload.bin
~~~

Build both images:

~~~bash
docker build -f Dockerfile.split -t whiteout-demo:split .
docker build -f Dockerfile.single -t whiteout-demo:single .
~~~

Inspect history and size:

~~~bash
docker history whiteout-demo:split
docker history whiteout-demo:single
docker image inspect --format '{{.Size}}' whiteout-demo:split
docker image inspect --format '{{.Size}}' whiteout-demo:single
~~~

Verify the final filesystem:

~~~bash
docker run --rm whiteout-demo:split sh -c 'test ! -e /payload.bin && echo "payload absent"'
docker run --rm whiteout-demo:single sh -c 'test ! -e /payload.bin && echo "payload absent"'
~~~

Neither container sees **/payload.bin**. However, the **split** image still contains a layer holding the file's data prior to deletion; the **single** image typically excludes that data from its resulting layer. This directly illustrates the difference between the final filesystem state and data stored in layer history.

## 7. Whiteouts Are Not a Tool for Securely Erasing Sensitive Data

A dangerous mistake is copying a secret into an image and deleting it in a later build step:

~~~dockerfile
FROM alpine:3.20
COPY deploy-token.txt /run/secrets/deploy-token.txt
RUN rm /run/secrets/deploy-token.txt
~~~

Containers created from the final image will not see the token file. However, the layer created by the `COPY` instruction can still contain the token. Anyone with access to the image can extract layers or inspect image blobs to recover that data.

A whiteout only alters the merged filesystem view. It does not overwrite old bytes, encrypt data, or guarantee removing blobs from registries or build caches.

If a secret was baked into a distributed image, treat that secret as compromised:

1. Revoke or rotate the credential.
2. Identify image tags, digests, and every place that received the image.
3. Replace the image with a build that never contained the secret.
4. Clean up old tags, images, and caches per registry and build system retention policies.
5. Audit build logs, artifacts, and other sources that may have recorded the credential.

Removing a tag from a registry does not necessarily delete layer blobs immediately. The registry may retain blobs referenced by other tags, under retention policies, or awaiting garbage collection. Coordinate secret incident response with registry administration.

## 8. How to Avoid Layers Containing Unnecessary Data

### Combine Creation and Cleanup in the Same Step

When you need to download packages or generate temporary build artifacts, remove temporary data within the same `RUN` step when appropriate:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Package index lists are deleted within the same installation step, preventing unnecessary data from persisting in a separate lower layer. This also keeps the image smaller.

### Use Multi-Stage Builds

Multi-stage builds separate compilation environments from the final runtime image. Build tools and intermediate files can stay in the builder stage while the final stage receives only runtime artifacts.

~~~dockerfile
FROM golang:1.23 AS builder
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/service ./cmd/service

FROM alpine:3.20
COPY --from=builder /out/service /usr/local/bin/service
ENTRYPOINT ["/usr/local/bin/service"]
~~~

The final image starts from the Alpine stage and copies the artifact from the builder. Layers belonging only to the builder stage are excluded from the final image manifest, though they may still reside in local build caches. Distinguish published images from cached data retained by the builder.

### Use Secret Mounts During Builds

With BuildKit, you can temporarily mount a secret during a `RUN` step so build tools can use it without persisting the secret into the resulting layer:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=repo_token \
    TOKEN="$(cat /run/secrets/repo_token)" && \
    ./fetch-private-dependency.sh
~~~

Build with the secret supplied from the environment:

~~~bash
docker build --secret id=repo_token,src=./repo-token.txt -t service:1.0 .
~~~

The secret path in the example is for practice environments only. Never commit secret files to repositories or build contexts. A BuildKit secret mount supplies the secret only while that build step runs; scripts must still avoid printing the secret to logs, writing it into artifacts, or copying it to another path in the layer.

Do not use `ARG` or `ENV` as long-term storage for secrets in a Dockerfile. Values can appear in metadata, build history, or the image environment depending on how they are used.

### Restrict the Build Context

Create a **.dockerignore** file to exclude files that should not be sent to the build context:

~~~text
.git
.env
*.pem
*.key
repo-token.txt
node_modules
dist
~~~

Tailor this list to your project. Avoid placing secrets in the context whenever unnecessary; ignoring files is a useful safeguard, not a substitute for proper secret management.

## 9. Layers, Image Size, Cache, and Registries

Whiteouts affect how image sizes are interpreted and how images are distributed:

- **A small final filesystem does not mean a small image.** Whiteout-hidden files can still live in earlier layers.
- **Immutable layers can be shared.** If multiple images reference the same layer, registries or hosts can reuse that blob.
- **Deleting files in a new layer does not shrink old layers.** To remove data from a released image, rebuild the image so the data never enters retained layers.
- **Pushing a new tag does not immediately delete historical data.** Unreferenced blobs may remain until the registry cleans them up according to policy.
- **Build caches have their own lifecycle.** Removing an image does not necessarily clear builder caches; caches may retain inputs or intermediate artifacts that need separate management.

When evaluating an image, inspect these together:

~~~bash
docker image ls
docker history --no-trunc service:1.0
docker image inspect service:1.0
~~~

**docker image ls** shows the image size as displayed by Docker. **docker history** helps identify which build steps created large layers. **docker image inspect** provides metadata and total image size. Metrics can be affected by shared layers, compression, and builders; do not mechanically sum history lines to derive exact download volume.

## 10. Troubleshooting Process When Files Are Deleted but the Image Remains Large

When an image has an unusually large size despite large files missing from the final filesystem, investigate in this order:

1. Identify the path and Dockerfile step that created the file.
2. Check whether deletion occurred in a separate layer or in the same `RUN` step as creation.
3. Use **docker history** to locate the layer that created the data and the layer that deleted it.
4. Inspect image contents with a layer analysis tool if you need to see which files remain inside blobs.
5. Update the Dockerfile to create and clean up temporary data in the same layer, or move build artifacts to a multi-stage build.
6. Rebuild the image and verify the final filesystem, history, and size.
7. If the old image was already pushed, handle tags, digests, caches, and retention per registry procedures.

Never attempt to patch a published layer directly. Images are designed to be immutable; the reliable approach is building a new image from a corrected Dockerfile and inputs.

## 11. Common Misconceptions

**"The `rm` command removes bytes from the entire image."** A delete command updates the current step's filesystem. If the file exists in an earlier layer, the new layer needs a whiteout to hide the path; old bytes remain in the earlier layer.

**"A whiteout is an empty file that shows up inside the container."** Whiteout names in OCI archives are metadata representing deletion. When applying layers, tools process them and do not expose whiteout markers as ordinary files in the merged filesystem.

**"Deleting a whole directory is always the same as deleting individual files."** Deleting one path and making a directory opaque have different scopes. An opaque whiteout hides inherited contents of the directory from lower layers, whereas a regular whiteout targets a single path.

**"Creating and deleting across two `RUN` commands equals one `RUN` command."** Each `RUN` step typically creates a layer. Deleting in a later step leaves the earlier step's data in the image. Creating and deleting in the same step ensures the step's final snapshot does not retain that file.

**"A secret deleted from the container is safe."** The secret may still exist in older layers, build caches, registry blobs, logs, or other artifacts. Treat any credential ever placed into an image as potentially compromised and rotate it.

**"Deleting a tag from a registry deletes every layer."** Blobs may still be referenced by other tags or retained under retention policies. Garbage collection is usually a separate process.

## 12. Check Your Understanding

Explain or work through the following scenarios:

1. Layer A creates **/opt/app/debug.log**, and layer B runs **rm /opt/app/debug.log**. Why does the container not see the file while the image can still hold the log data?
2. An upper layer contains **/etc/app/.wh.old.conf**. What effect does this whiteout have when merging filesystems?
3. The **/var/cache** directory in an upper layer contains the **.wh..wh..opq** marker. Which contents from lower layers are affected, and do new files in the upper layer appear?
4. Why does creating and deleting a file in a single `RUN` instruction typically produce a smaller image than creating it in one `RUN` and deleting it in the next?
5. A developer copies a token into an image and deletes it in a later layer. Where could the token still exist, and what actions must be taken?
6. Why do multi-stage builds keep builder layers out of the runtime image while still requiring build cache management?
7. Use **docker history** and **docker image inspect** to compare the two images built from the Section 6 example. Explain why their final filesystems look identical while their image sizes differ.

## 13. Key Takeaways

- Images are assembled from immutable filesystem layers. New layers describe deltas relative to earlier layers.
- Whiteouts represent deleting a lower-layer path. In OCI tar layers, regular whiteouts use the name **.wh.<filename>**.
- **.wh..wh..opq** marks an opaque directory, excluding that directory's contents from lower layers in the merged filesystem.
- Whiteouts make files disappear from the merged filesystem without erasing bytes from older layers. Consequently, images can remain large even when files no longer appear at runtime.
- Creating and cleaning up temporary data in the same build step, using multi-stage builds, and using BuildKit secret mounts reduce unnecessary layers and prevent baking secrets into images.
- When a secret has entered a distributed image, rotate the credential and handle images, caches, tags, blobs, and related artifacts according to proper incident procedures.
