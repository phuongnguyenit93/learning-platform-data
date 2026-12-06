# Layers, Configuration Metadata, and Image Build History

A Docker image is not just a directory containing application code. An image is a collection of **layered filesystem content (layers)**, **configuration metadata**, and the descriptions needed by the runtime to create a container. During a build, Dockerfile/BuildKit produces intermediate results; after the build, the image is identified by digests and can be distributed via a registry. Understanding how these pieces connect explains why two images share many layers, why editing a single `LABEL` can change the image ID even when files do not change, and why `docker history` is not a copy of the original Dockerfile.

This lesson belongs to the **Images and Layers** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. A solid foundation in Docker Engine, images, containers, Dockerfiles, BuildKit, and Compose supports size optimization, cache improvement, runtime resource control, supply-chain artifact traceability, and deployment troubleshooting. The focus is on image structure under the common Docker/OCI model, how to inspect it using the Docker CLI, and the practical meaning of layers, config, and history.

## 1. Overall Model of a Docker Image

An image typically consists of the following components:

1. **Manifest:** describes an image for a specific platform, referencing the **config** object and a list of **filesystem layer blobs**. Each descriptor contains information such as media type, digest, and size.
2. **Image config:** JSON data describing default container settings (`Cmd`, `Entrypoint`, `Env`, `User`, `WorkingDir`, `Labels`, ...) and root filesystem/historical build information (`rootfs`, `history`, ...).
3. **Filesystem layers:** layered filesystem changes ordered sequentially. When applied from the base layer to the top layer, they form a filesystem view.
4. **Image index / manifest list (if present):** points to manifests for multiple architectures/operating systems, such as Linux `amd64` and Linux `arm64`.

```mermaid
flowchart TB
    REF["Image reference: registry.example/app:1.2"] --> IDX{"Image index\n(if multi-platform)"}
    IDX --> M1["Manifest linux/amd64"]
    IDX --> M2["Manifest linux/arm64"]
    M1 --> CFG1["Config JSON: ENV, CMD, LABEL, rootfs, history"]
    M1 --> L1["Base layer blob"]
    M1 --> L2["Application layer blob"]
    M2 --> CFG2["Config JSON for arm64"]
    M2 --> L3["Layers for arm64"]
```

For an image with only a single manifest, a registry reference can point directly to that manifest without going through an image index. Docker/OCI use compatible media types and formats; details such as layer compression, attestations, or how builders export artifacts may vary by tool and registry.

**Important distinction:** the manifest and config are **artifact metadata**, not directories the user will see under `/` when running a container. The content the application sees is combined from the filesystem layers and any mounts applied when the container runs.

## 2. What Is a Filesystem Layer?

A **filesystem layer** represents a set of changes relative to the filesystem state of the layer below: adding files, changing file contents, changing file metadata, or marking an existing file as deleted. A layer **is not necessarily a full copy** of the directory tree.

Hypothetical example:

| Layer | Change in That Layer | Resulting Layered View |
| --- | --- | --- |
| Layer A (base) | Contains `/bin/sh`, `/etc/os-release` | User sees basic system files |
| Layer B | Adds `/app/config.txt` | Base file tree + `/app/config.txt` |
| Layer C | Replaces `/app/config.txt`, adds `/app/main` | New config content obscures the old one, plus program added |
| Layer D | Marks `/app/config.txt` as deleted | File no longer appears in the unified view |

In many Linux implementations, Docker uses a layered/copy-on-write filesystem such as overlayfs to represent layers at runtime. However, **the exact layer storage mechanism** depends on the snapshotter/storage driver and Docker Engine platform; you should not treat a single driver name as the sole definition of an image.

### Adding, Overwriting, and Deleting Do Not Modify Old Layers

Image filesystem layers follow a **content-immutable** model. When a later layer overwrites a file, it creates a difference in the upper layer rather than modifying data in the previous layer's blob. When a file from a base layer is deleted in a later layer, the layer format has a way to represent deletion, typically via a **whiteout** or equivalent deletion marker. The file is hidden from the final view, yet the data in the old layer **may still exist in the image**.

```dockerfile
FROM alpine:3.21
RUN printf 'temporary data\n' > /tmp/generated.txt
RUN rm /tmp/generated.txt
```

This example creates a file in one step and deletes it in the next step. Although `/tmp/generated.txt` may not be visible after the build, the content written into the earlier layer may still be present in the artifact. Therefore, **do not put secrets into a layer and then delete them in the next layer**; deleting the file later does not guarantee removing its traces from the image.

If temporary data is created and deleted **within the same `RUN` step**, the temporary data may not appear in that step's final filesystem diff; however, you must still avoid writing secrets to logs, build cache, metadata, or other outputs. For build secrets, use BuildKit's temporary secret-mounting mechanism.

### What Does Layer Sharing Save?

Two images based on the same base image and having identical filesystem layers can **reuse content** by digest in the cache/local image store and when distributed through registries that support deduplication. This can reduce the data that needs to be stored or re-downloaded.

However, the sizes Docker displays can differ across:

- **Compressed blob** size for distribution through a registry;
- **Uncompressed filesystem diff** size when unpacked;
- Aggregate/virtual image size reported by tools;
- **Shared** space across multiple images;
- Container **writable layer** and volume/bind mount data.

Do not sum the image sizes in `docker image ls` and conclude that they represent separate physical disk space occupied on disk.

## 3. Image Config: Metadata Used When Creating Containers

The **image config** provides default configuration and partial information about how the image was created. This is separate from filesystem changes.

| Dockerfile / Setting | Field Typically Observed in Image Config | Role at Runtime |
| --- | --- | --- |
| `CMD [...]` | `Config.Cmd` | Default command when not overridden |
| `ENTRYPOINT [...]` | `Config.Entrypoint` | Default startup executable |
| `ENV KEY=value` | `Config.Env` | Default environment variables |
| `LABEL key=value` | `Config.Labels` | Descriptive metadata for the image |
| `USER ...` | `Config.User` | Default process user |
| `WORKDIR ...` | `Config.WorkingDir` | Default working directory |
| `EXPOSE ...` | `Config.ExposedPorts` | Declares intended ports; does not publish them automatically |
| `VOLUME ...` | `Config.Volumes` | Declares default volume mount points |
| `STOPSIGNAL ...` | `Config.StopSignal` | Signal used to stop the container if not overridden |
| `HEALTHCHECK ...` | `Config.Healthcheck` | Default health check instruction |

Example:

```dockerfile
FROM alpine:3.21

ENV APP_MODE=production
LABEL org.opencontainers.image.title="example-service"
EXPOSE 8080
USER 10001:10001
CMD ["sh", "-c", "echo mode=$APP_MODE"]
```

Instructions such as `ENV`, `LABEL`, `CMD`, `ENTRYPOINT`, `USER`, `EXPOSE`, and `STOPSIGNAL` primarily change **config metadata**, normally without creating a filesystem layer containing new files. However, **do not generalize that all configuration instructions have no filesystem effect**: for example, `WORKDIR` may create a directory if it does not yet exist, and other options have builder-specific behavior. Always rely on actual image output.

`EXPOSE 8080` does not make the host listen on port 8080 and does not replace `docker run -p` or Compose networking configuration. `VOLUME` does not embed persistent data inside the image itself; volume mounting happens when the container runs.

### Viewing Image Config via CLI

```bash
docker image inspect alpine:3.21
```

The JSON output contains fields provided by the Engine, which may include `Id`, `RepoTags`, `RepoDigests`, `Config`, `RootFS`, size, and platform information. Query the specific fields you need instead of reading a long JSON blob:

```bash
docker image inspect --format '{{json .Config}}' alpine:3.21

docker image inspect --format \
  'id={{.Id}} architecture={{.Architecture}} os={{.Os}}' \
  alpine:3.21

docker image inspect --format '{{json .Config.Env}}' alpine:3.21
docker image inspect --format '{{json .Config.Labels}}' alpine:3.21
```

Similar patterns can be applied to images you build yourself. A field's value may be empty or absent depending on the image and Engine version; `docker image inspect` is a **snapshot of metadata for a specific image in the local Engine**, and does not necessarily present the full multi-architecture manifest from the registry.

### Image Config Is Not Container Config

When creating a container, Docker takes defaults from the image and applies overrides from `docker run`/Compose: command, environment, user, hostname, mounts, networks, resource limits, labels, and other runtime options. Therefore:

```bash
# Original metadata in the image
docker image inspect --format '{{json .Config.Env}}' alpine:3.21

# Metadata of an already-created container
docker container inspect --format '{{json .Config.Env}}' demo-container
```

The second command requires container `demo-container` to exist. The two lists may differ because environment variables on the container can be added or overridden. Similarly, CPU/RAM limits typically belong to container/cgroup runtime configuration, **not the content of filesystem layers**.

## 4. Image Build History: What Does `docker history` Reflect?

Build history is a list of records describing the steps that created an image or the metadata associated with them. In the CLI:

```bash
docker image history alpine:3.21
```

You can view full retained command information:

```bash
docker image history --no-trunc alpine:3.21
```

Typical columns:

| Displayed Field | Interpretation |
| --- | --- |
| `IMAGE` | Layer/intermediate ID as presented by the CLI; may show `<missing>` on rows |
| `CREATED` | Creation timestamp recorded in metadata |
| `CREATED BY` | Description of the command or builder step used; may not match the Dockerfile verbatim |
| `SIZE` | Size associated with the step's change; not always separate physical disk space |
| `COMMENT` | Notes generated by the build tool when present |

Docker history is normally displayed **from the newest step at the top down to older steps**. It helps identify what changes a build produced and where size may have grown, but its limitations must be understood.

**A history entry does not mean a filesystem layer.** An `ENV` or `LABEL` step can create a history record without a corresponding filesystem layer (`empty_layer` in OCI/Docker metadata). `RUN`, `COPY`, and `ADD` typically relate to filesystem changes, though a builder may merge, optimize, or produce an empty result depending on the case. Do not treat **the number of history lines** as **the number of filesystem layers**.

Furthermore, `CREATED BY` is a description from the builder, **not a trusted copy of the original Dockerfile**. BuildKit may display commands with prefixes/extra details; images that were imported, squashed, built with multiple stages, or created with other tools may have unexpected history.

### History Assists With, But Does Not Prove, Provenance

History can be useful for spotting notable commands such as package installations or dependency downloads. However, an image with reasonable-looking `CREATED BY` lines **does not prove trustworthy provenance**; this information can be missing, altered, or generated by the image-creation tool.

For supply-chain traceability, combine digests, registry source, commit/revision, SBOM, provenance/attestation, signatures, and appropriate verification policies. Do not conclude an image is safe merely because `docker history` shows no suspicious commands.

## 5. Image ID, Tag, Manifest Digest, and Layer Digest

Several identifiers relate to an image; confusing them complicates releases and troubleshooting.

| Term | Illustrative Form | What It Actually Is |
| --- | --- | --- |
| **Name and tag** | `my-api:1.2` | Human-friendly reference; a tag can be repointed to another artifact |
| **Local Image ID** | `sha256:<digest>` | Typically the digest of the **image config JSON** managed by the local Engine |
| **RepoDigest** | `registry.example/my-api@sha256:<digest>` | Content-addressed reference in a registry, typically the manifest or index digest |
| **Manifest digest** | `sha256:<digest>` | Digest of the **manifest**, distinct from the config digest |
| **Layer digest in manifest** | `sha256:<digest>` | Digest of the distributed layer blob, typically compressed content |
| **DiffID** | `sha256:<digest>` | Digest of the filesystem layer in **uncompressed** form |

**Do not assume `image ID = RepoDigest = layer digest`.** They may share the `sha256:` prefix yet hash **completely different objects**.

For common OCI/Docker images:

- The manifest references the **config digest** and the list of **layer blob digests**.
- The image config contains `rootfs.diff_ids`: the **uncompressed** digests of the filesystem diffs in order.
- `history` may have more entries than `diff_ids` because some steps only modify metadata.
- Layers may be compressed with gzip, zstd, or another format depending on media type/builder/registry; the compressed blob digest **does not necessarily** equal the DiffID after decompression.
- An image index can reference multiple platform manifests; the **index** digest differs from each member manifest/config digest.

### Example Checking Local Fields

```bash
docker image inspect --format 'id={{.Id}}' alpine:3.21
docker image inspect --format 'tags={{json .RepoTags}}' alpine:3.21
docker image inspect --format 'repo_digests={{json .RepoDigests}}' alpine:3.21
docker image inspect --format 'diff_ids={{json .RootFS.Layers}}' alpine:3.21
```

`.RootFS.Layers` typically displays the sequence of DiffIDs in Docker Engine's representation. `.RepoDigests` can be **empty** for images built purely locally that have not been pulled/pushed in a way that records registry references; an empty array must not be treated as a broken image.

To inspect an index/manifest in a registry without confusing it with a platform-selected image in the local Engine, you can use a registry-aware tool such as:

```bash
# Requires registry connectivity and a Docker Buildx version supporting this command
docker buildx imagetools inspect nginx:alpine
```

Returned information depends on the image/registry and tool. `docker image inspect` and `docker buildx imagetools inspect` serve **two different views**: the local image already present and the artifact/manifest on the registry.

### Why Does Pinning Digests Help Version Control?

If you only use `image: my-api:latest`, the `latest` tag can change on subsequent pushes. Using a digest reference such as:

```text
registry.example/team/my-api@sha256:<actual-digest>
```

specifies the artifact content served by the registry according to the chosen digest. The string `<actual-digest>` here is a placeholder, not an immediately runnable digest.

However, **pinning a digest does not replace trusting the source**. A malicious artifact also has an immutable digest. You must verify provenance, signatures if required by policy, source policies, and security updates. For multi-platform images, you must understand whether the digest pins the **index** or **a single platform's manifest**.

## 6. Distinguishing Layer Types When a Container Runs

When creating a container from an image, Docker does not directly modify the immutable filesystem layers of the image. A common implementation creates an additional **writable layer** for the container and combines it with the image layers.

```mermaid
flowchart TB
    B["Image base layers: read-only"] --> C["Image application layers: read-only"]
    C --> W["Container writable layer: copy-on-write"]
    W --> V["Unified filesystem seen by the process"]
    VOL["Named volume or bind mount"] -. "Mounted at chosen path" .-> V
```

When a container writes to a file originating from the image, copy-on-write may create a copy/state change in the writable layer. When the container is removed, **the container's writable layer** is typically removed with it. Conversely, named volumes/bind mounts are independent storage resources governed by Docker and host policies.

| Operation | Main Consequence |
| --- | --- |
| `docker restart CONTAINER` | Reuses the same container object; does not automatically create a new image |
| `docker rm CONTAINER` | Removes the container object and its writable layer |
| `docker run IMAGE` | Creates another container with its own writable layer |
| Bind-mount a host directory | Exposes host data at the container's mount path |
| Named volume | Data has its own lifecycle and can be reused by other containers |
| Rebuild the same image tag | May create new image/config/layers; old containers do not automatically switch versions |

Image filesystem layers **are not an appropriate place to store databases or continuously changing business data**. Dockerfiles should produce stable application artifacts; persistent data requires an appropriate volume or storage service design.

## 7. Hands-On: Observing Layers, Metadata, and History

This section uses a small Dockerfile and three build versions to demonstrate:

- Changing **metadata** (`LABEL`) can change the image ID while keeping the filesystem DiffID sequence identical.
- Changing **the content of a `COPY`-ed file** changes the filesystem content.
- `docker image history` can contain metadata lines that do not correspond to a new filesystem diff.

**Prerequisites:** Docker Engine or Docker Desktop running Linux containers, Docker CLI with permission to build images, access to `alpine:3.21`, and a dedicated lab directory on the CLI machine. Example commands use Bash/sh syntax; if working in PowerShell, create the two files using an editor and run the corresponding Docker commands.

### Step 1. Create Input Files

Create `message.txt`:

```text
Hello from image layer v1
```

Create `Dockerfile` in the same directory:

```dockerfile
FROM alpine:3.21

WORKDIR /app
COPY message.txt /app/message.txt
RUN printf 'generated at build\n' > /app/build-info.txt

ENV APP_MODE=demo
LABEL org.opencontainers.image.title="layer-lab" \
      org.opencontainers.image.version="1.0"

CMD ["sh", "-c", "cat /app/message.txt && cat /app/build-info.txt && echo mode=$APP_MODE"]
```

**Analysis before building:**

- `FROM` selects the base image; base layers can be reused.
- `WORKDIR /app` sets the working directory and may create the directory if it does not yet exist.
- `COPY` brings the file into the image filesystem; the file content belongs to a filesystem diff.
- `RUN` executes at build time and creates `build-info.txt` in the image filesystem.
- `ENV` and `LABEL` write config metadata; they do not create an `APP_MODE` file or label file in `/app`.
- `CMD` records the default run command; it **is not executed at build time**.

### Step 2. Build Image Version 1

```bash
docker build -t layer-lab:v1 .

docker image ls layer-lab
docker image history layer-lab:v1
docker image history --no-trunc layer-lab:v1
```

Observe the `COPY`, `RUN`, `ENV`, `LABEL`, and `CMD` lines or their builder-generated representations. Do not expect every Dockerfile line to become exactly one filesystem layer with size greater than zero.

Inspect config and DiffIDs:

```bash
docker image inspect --format \
  'id={{.Id}} labels={{json .Config.Labels}}' \
  layer-lab:v1

docker image inspect --format \
  'env={{json .Config.Env}} cmd={{json .Config.Cmd}}' \
  layer-lab:v1

docker image inspect --format \
  '{{json .RootFS.Layers}}' \
  layer-lab:v1
```

You can run a short-lived container to view the filesystem after applying layers:

```bash
docker run --rm layer-lab:v1
```

Expected output includes the content of `message.txt`, the line `generated at build`, and `mode=demo`.

### Step 3. Change Only Metadata and Build Version 2

In `Dockerfile`, **change only**:

```dockerfile
org.opencontainers.image.version="1.0"
```

to:

```dockerfile
org.opencontainers.image.version="1.1"
```

Then run:

```bash
docker build -t layer-lab:v2 .

docker image inspect --format \
  'id={{.Id}} diff_ids={{json .RootFS.Layers}}' \
  layer-lab:v1

docker image inspect --format \
  'id={{.Id}} diff_ids={{json .RootFS.Layers}}' \
  layer-lab:v2
```

Under the example conditions and with unchanged filesystem inputs, **the config IDs of the two images are expected to differ** because the label value changed, while **the filesystem DiffID sequences are expected to be identical**. This is the core demonstration of the difference between **image metadata** and **layer content**.

If the result differs from expectations, check whether build inputs, base image version, platform, builder, `RUN` output, or non-deterministic factors changed. A non-reproducible build can alter layers even when the Dockerfile looks similar.

### Step 4. Change File Content and Build Version 3

Edit `message.txt` to:

```text
Hello from image layer v3 - content changed
```

Build:

```bash
docker build -t layer-lab:v3 .

docker image inspect --format \
  'id={{.Id}} diff_ids={{json .RootFS.Layers}}' \
  layer-lab:v2

docker image inspect --format \
  'id={{.Id}} diff_ids={{json .RootFS.Layers}}' \
  layer-lab:v3

docker image history layer-lab:v3
docker run --rm layer-lab:v3
```

The DiffID sequence is **expected to differ** because the `COPY`-ed file changed content. Some steps after `COPY` may be rebuilt because their cache depends on the earlier layer's output, even if a step's individual filesystem output might happen to match before. Do not conclude every DiffID above necessarily changes without checking actual content.

### Step 5. A Tag Is a Reference, Not a Layer Copy

```bash
docker tag layer-lab:v1 layer-lab:alias

docker image inspect --format \
  'id={{.Id}} tags={{json .RepoTags}}' \
  layer-lab:v1

docker image inspect --format \
  'id={{.Id}} tags={{json .RepoTags}}' \
  layer-lab:alias
```

Both references point to **the same image ID** right after tagging. `docker tag` does not rebuild the image and does not create new filesystem layers. That is completely different from changing a `LABEL` and building an image with a new config.

### Step 6. Clean Up Experimental Images

```bash
docker image rm \
  layer-lab:alias \
  layer-lab:v1 \
  layer-lab:v2 \
  layer-lab:v3
```

Remove only the image tags **created by the exercise**. If an image is still used by another container, Docker may refuse removal; check the relevant container rather than blindly adding `-f` to force removal. Removing a tag does not necessarily delete blobs still referenced by other images/caches.

## 8. Build Cache, Instruction Ordering, and Layer Impact

BuildKit can reuse results from previous build steps if relevant inputs have not changed. On a cache hit, the builder does not need to re-execute that step in the same way as a cache miss. Dockerfile design should allow rarely changing steps to be reused while still producing the right artifact.

Node.js example:

```dockerfile
FROM node:22-alpine

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY src/ ./src/

CMD ["node", "src/server.js"]
```

Illustrative example (assuming valid `package-lock.json` and `src/` directory): separating the `COPY` of dependency manifests and `npm ci` before `COPY src/` ensures normal source code edits do not automatically alter the inputs to the dependency installation step. Putting `COPY . .` before `RUN npm ci` can cause unrelated changes to invalidate the dependency installation cache.

**However, a cache key is not simply a "hash of the Dockerfile line."** BuildKit considers the instruction and relevant inputs such as filesystem context, mounts, platform, build args, and dependency data depending on the operation. Timestamps, network sources, or non-deterministic commands can affect reproducibility even when some cache keys remain unchanged.

### `RUN` and Filesystem Layers

Each `RUN` step can create a filesystem diff; combining dependent operations in the same `RUN` can avoid leaving temporary data in an earlier layer, for example:

```dockerfile
RUN apk add --no-cache ca-certificates \
    && update-ca-certificates
```

Do not merge every command into one giant `RUN` just to have "fewer layers": that can reduce cache effectiveness, make inspection harder, and hurt maintainability. Optimization must balance **reproducibility, small artifact size, caching, and clarity**. The `apk add` package in the example is illustrative for Alpine bases; for other bases, use the appropriate package manager.

### BuildKit's `RUN --mount` Does Not Necessarily Create Image Content

BuildKit provides specialized build-time mounts:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=cache,target=/var/cache/apk \
    echo "Build step with a cache mount"
```

A `cache` mount creates a builder-managed data area reused across builds; **cache mount contents do not automatically become part of the final filesystem layer**. Similarly, `RUN --mount=type=secret` provides temporary secret data to a build step according to builder configuration; secret data is not automatically copied into image layers, though a script could still intentionally write it to output if misprogrammed.

Do not confuse **BuildKit cache** with **layers pushed to a registry** or **a container's writable layer**. These mechanisms have different lifecycles and purposes.

## 9. History, Metadata, and Supply-Chain Security

Because config, history, and layers are distributed with the image according to the distribution mechanism, anyone with access to the artifact can see more information than the Dockerfile author might expect.

### What Must Not Be Put Into an Image

- **Passwords, tokens, private keys, or private certificates** in `COPY`, `ADD`, `RUN`, `ENV`, or `LABEL`.
- Sensitive data downloaded in one layer and `rm`-ed in the next layer.
- Secrets passed via build args that later inadvertently appear in history, config, provenance, or build logs.
- `.env` files, `.ssh`, credential caches, or internal documents needlessly included in the build context.

`ARG` is not automatically a safe mechanism for storing secrets. Even though a build arg does not necessarily remain as a container environment variable, its value can still leak via commands, history, cache, or build metadata depending on usage and builder.

Good practices:

1. **Use `.dockerignore`** to shrink the build context and exclude unnecessary files from the build.
2. **Use BuildKit secret/SSH mounts** to supply credentials at build time, and ensure commands do not write them into the artifact.
3. **Use multi-stage builds** to bring only the needed binary/artifact into the final image rather than the entire compiler, source, and temporary directories.
4. **Inspect the final image** with `docker image inspect`, `docker image history --no-trunc`, and appropriate scanners; when needed, inspect layer contents following approved procedures.
5. **Attach controlled provenance metadata** such as revision, source repo, and build version, without treating self-declared labels as proof of trust.
6. **Pin and verify artifacts** by digest along with signatures, provenance/attestation, SBOM, and source policies as required.

`docker image history --no-trunc` can expose values embedded in build commands; therefore, when sharing diagnostic output, review and redact sensitive information before pasting into issues, chat, or logs.

### Multi-Architecture Images Must Be Checked Per Platform

A tag like `nginx:alpine` may reference an image index containing multiple manifests. Two machines with different architectures may pull **two different configs/layers** from the same tag or index digest. When comparing `docker image inspect` outputs, record the OS/architecture/variant and corresponding manifest.

Multi-platform builds via Buildx may produce additional artifacts such as attestations depending on configuration and output; those artifacts should not be mistaken for filesystem layers mounted by containers.

## 10. Diagnosing Issues Related to Layers and History

| Symptom | Possible Cause | Approach |
| --- | --- | --- |
| Edited `LABEL` and image ID changed even though files stayed the same | Config JSON changed; filesystem DiffIDs may remain unchanged | Compare `.Id`, `.Config.Labels`, `.RootFS.Layers` |
| `docker history` has more rows than layer count | Metadata-only history entries have no filesystem diff | Distinguish `.RootFS.Layers` from history |
| Subsequent build is slow despite changing only a few files | Cache invalidated due to `COPY`/`RUN` order, changed context, or build config | Check Dockerfile and BuildKit logs; optimize dependent steps |
| Deleted file in later step but image is still large | Content exists in earlier layer and is only hidden by a whiteout | Avoid generating large files in earlier layers; use multi-stage or clean up in the same step |
| Sum of `docker image ls` exceeds actual disk usage | Multiple images share layers; size calculation differs | Check `docker system df -v`, driver/snapshotter, and filesystem |
| Same image ID but different RepoTags | Multiple tags point to the same config/image | Inspect `.RepoTags` and tagging workflow |
| `RepoDigests` empty for self-built image | Artifact does not yet have a registry digest reference recorded by local Engine | Verify build/push/pull method; do not treat as image error |
| Same tag on different machines has different layers | Tag changed, different platform, different registry/mirror, or builder | Compare digest, OS/arch, and registry source |
| `docker restart` still runs old application files | Container retains the rootfs/image used when it was created | Deploy a new container from the new image; keep data in volumes |
| Label shows right version but binary mismatches | Declared metadata does not reflect actual content | Cross-check binary/files, digest, source, attestation, and pipeline |
| Secret found in `docker history` or layer | Secret was saved into artifact or build metadata | Revoke/rotate secret, fix build, create and release a clean image; do not just delete the tag |
| `docker history` output lacks original Dockerfile | History is generated by builder and may be abbreviated or transformed | Also rely on trusted repository/source/provenance |

To inspect quickly without opening a shell inside a container:

```bash
docker image inspect IMAGE
docker image history --no-trunc IMAGE
docker image ls
docker system df -v
```

Replace `IMAGE` with an actual reference. `docker system df -v` reports usage from the perspective of Docker Engine and caches managed by the Engine; it does not replace measuring the entire host filesystem. When working across multiple machines, use `docker context show` to confirm which Engine the CLI is connected to.

## 11. Practical Workflow When Releasing an Image

Suppose a deployment team wants to release `orders-api` from `1.0` to `1.1`. Rather than just building and tagging `latest`, a workflow might look like:

1. **Identify inputs:** Dockerfile, base image, package lockfile, source revision, and target platforms.
2. **Controlled build:** use BuildKit, `.dockerignore`, multi-stage builds, and secure secret-provisioning mechanisms.
3. **Inspect the artifact:** check `Config`, `RootFS.Layers`, history, image size, and signs of unwanted data.
4. **Test the application:** create a test container and verify behavior; note that changing `CMD`/`ENV` only affects default config, which can be overridden at runtime.
5. **Scan and verify:** run vulnerability scans, SBOM generation, and provenance/signing per policy requirements.
6. **Publish and record digest:** record the manifest or image index digest from the registry, along with platforms and build info needed for traceability.
7. **Deploy the chosen image:** use the digest when appropriate, creating a new container rather than merely running `docker restart` on the old container.
8. **Post-deployment verification:** cross-check image ID/digest, container ID, logs, healthchecks, resource limits, and access results.

This workflow shows that **layers**, **metadata**, **history**, **runtime config**, and **registry digests** are distinct links. Consistency among them must be verified rather than inferred from a tag name or a single history line.

## 12. Knowledge Self-Check

1. What components does a Docker image typically consist of? How does an image manifest differ from an image config?
2. Does a filesystem layer represent the entire directory tree or changes relative to the layer below?
3. Why does creating a secret in one layer and deleting it in a later layer not guarantee the secret disappears from the image?
4. How do `LABEL` and `ENV` differ from `COPY` and `RUN` in their impact on metadata and the filesystem?
5. Does a history entry always correspond to exactly one filesystem layer? Why or why not?
6. Which type of digest does `docker image inspect --format '{{json .RootFS.Layers}}' ...` show in common representations?
7. Are Image ID, `RepoDigest`, and layer blob digest three names for the exact same `sha256` value?
8. Why can `RepoDigests` be empty for locally built images?
9. Can editing a `LABEL` and rebuilding change the image ID while keeping DiffIDs unchanged?
10. When editing the content of a `COPY`-ed file, what can happen to the cache of subsequent build steps?
11. Why is `docker tag` not the same as `docker build`?
12. How does data in a container's writable layer differ from data in an image layer or a named volume?
13. Why is `docker history --no-trunc` useful yet insufficient to prove the safety or provenance of an image?
14. Why can a multi-architecture tag yield different image configs and layers on two hosts?
15. Is a BuildKit cache mount a default filesystem layer included inside a pushed image?
16. What evidence is needed beyond image tags/labels to safely deploy and verify the supply chain?

**Key takeaway:** **Filesystem layers** describe stackable file changes; **image config** stores runtime defaults and metadata; **history** describes image creation steps without mapping one-to-one with layers. **Image ID, manifest digest, blob digest, and DiffID** hash different objects; **tags** are merely mutable reference names. When optimizing or troubleshooting Docker images, inspect configuration, history, layer sequence, platform, and artifact provenance before deployment.
