# Offline image transfer with save/load and platform verification

## 1. When do you need to transfer Docker images without an online registry?

In standard setups, servers use `docker pull` to fetch images from a registry. However, some **air-gapped** environments have no Internet access, production networks are isolated, registry connectivity is disrupted, or enterprises must vet artifacts before admitting them into secure network zones. In those cases, you can prepare images on a machine with registry access, **package them into an archive file**, transfer them through an approved channel, and load the images into Docker Engine at the destination.

Two core commands:

```bash
docker image save -o images.tar image-name:tag
docker image load -i images.tar
```

`docker image save` exports **images** already in a Docker Engine's image store into an archive. `docker image load` imports that archive into the target Docker Engine's image store. This is an **artifact transfer** mechanism; it does not start containers, transfer volumes holding data, or create a registry.

This lesson belongs to the **Registry** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Beyond Docker Engine, images/layers, Dockerfile/BuildKit, and Compose, offline image transfer requires identifying the **target platform** (`linux/amd64`, `linux/arm64`, etc.), safeguarding image origin, checking digests, managing storage resources, and troubleshooting deployment errors.

After this lesson, you will be able to:

1. Distinguish `docker image save/load` from `docker export/import`, `pull/push`, and Buildx artifact exports.
2. Prepare images with the **right OS/architecture/variant** for Docker Engine in an isolated network.
3. Create archives from one or multiple tags, compress files when appropriate, and understand archive contents/limits.
4. Transfer files safely, verify file checksums, and avoid tag collisions on target hosts.
5. Load images, compare Image IDs and platform metadata, and run controlled smoke tests.
6. Know when `--platform` can be used with `save`/`load`, and why it does not synthesize missing image variants.
7. Design an auditable air-gap workflow suitable for CI/CD, internal registries, and supply chain security.

> **Scope:** Examples primarily target Linux containers. Docker CLI, Docker Engine, and image stores have version differences in multi-platform support and `--platform` flags for `save`/`load`. Check `docker image save --help` and `docker image load --help` on your actual version. Never run destructive commands or touch production registries just to test this lesson.

## 2. How save/load works: packaging and reloading an image store

Typical offline workflow:

```mermaid
flowchart LR
    Registry["Connected registry"] -->|docker pull| Source["Source Docker Engine\nImage + config + layers"]
    Source -->|docker image save| Tar["Archive file .tar\nand checksum/metadata"]
    Tar -->|Approved transfer channel| Airgap["Isolated network"]
    Airgap -->|docker image load| Dest["Target Docker Engine\nImage store"]
    Dest -->|docker run / Compose| Container["Container running imported image"]
```

An image archive created by `docker image save` normally contains **image metadata**, filesystem layers, and reference/tag info stored by Docker. The archive is not a copy of all runtime data on the source machine.

| Component | Transferred by image save/load? | Explanation |
| --- | --- | --- |
| Image config: `CMD`, `ENTRYPOINT`, `ENV`, `USER`, etc. | **Yes** | Part of image configuration |
| Image filesystem layers | **Yes** | Needed to construct the image root filesystem |
| Repositories/tags recorded in archive | **Yes**, per references included in archive | Loading normally restores the packaged tags |
| Image ID / config hash | Config content is preserved | Same image config keeps matching Image ID |
| Running/stopped containers | **No** | Containers are distinct objects from images |
| Modified container writable layer | **No** | Never use save to back up runtime changes |
| Docker named volumes/bind mounts | **No** | Require separate backup/restore procedures |
| Docker networks, ports, runtime restart policies | **No** | These are container creation/runtime settings |
| Docker login credentials and registry permissions | **No** | Registry auth state is not included |
| Registry tag history, manifest signatures, SBOMs/referrers | **Not guaranteed** | Must transfer/verify these artifacts and metadata separately |
| BuildKit cache and cache mounts | **No** | Build cache is separate from image contents |

### 2.1. An archive file is not a Docker registry

A `docker image save` archive is a **transport file**. It does not run an HTTP Registry API, create repositories that other hosts can `docker pull` directly, or sync automatically across nodes.

Likewise, `docker image load` **loads images only into the exact Docker daemon the CLI connects to**, not into every Docker host or cluster-wide. If an application runs across multiple nodes, each node needs access either by loading locally or pulling from an **internal registry** serving that network.

### 2.2. Docker save archives and OCI image layouts are related yet distinct formats

Archives created by `docker image save` are generally called **Docker image archives**. When unpacked for inspection with appropriate tools, they often reveal files like `manifest.json`, config JSONs, and layer data, though exact internal structure varies by version/output format.

By contrast, an **OCI image layout** follows its own directory/format specification using `oci-layout`, `index.json`, and a `blobs/` directory. Do not treat an arbitrary `docker save` file as an OCI layout merely because it holds manifests/configs. Buildx exporter modes like `type=oci` or `type=docker` also differ in characteristics.

**Practical rule:** archives created with `docker image save` should be loaded with `docker image load`; when using another exporter/build tool, verify output format and the matching import tool.

## 3. Distinguishing save/load from export/import, pull/push, and Buildx

This is the most critical distinction when working with Docker images offline.

| Operation pair | Primary object | When to use |
| --- | --- | --- |
| `docker image save` / `docker image load` | **Image**: config, layers, tags | Offline image transfer between Docker Engines |
| `docker container export` / `docker image import` | **Container filesystem** exported to tar and imported as a new image | Special cases needing a flattened filesystem snapshot |
| `docker pull` / `docker push` | Image artifacts over **registry API** | Network sync via managed repositories |
| `docker buildx build --output ...` | **Build** output—OCI/docker archive/registry per exporter | Building artifacts from source, not copying arbitrary existing images |

### 3.1. Why not use docker export/import for normal image transfer?

Commands that are **not equivalent** to save/load:

```bash
# Syntax illustration for an existing container:
docker container export CONTAINER_NAME -o container-fs.tar
docker image import container-fs.tar image-name:new
```

`export` dumps a container's filesystem as a flat snapshot, losing original image layer structure, history, and execution metadata. Data inside mounted volumes is not preserved the way a proper volume backup does; mounts can even mask underlying paths.

`import` creates a brand-new image from that filesystem archive without original image metadata unless manually supplied. That loses `CMD`/`ENTRYPOINT` and causes runtime failures. **For deploying transferred images, prefer `save/load`.**

### 3.2. Why not simply use docker push/pull?

`push/pull` is the standard approach when a registry exists. However, it requires a reachable registry endpoint, access permissions, and supportive network rules. In air-gapped networks unable to reach the source registry, `save/load` provides a practical file-based transfer mechanism.

If the isolated network hosts an **internal registry**, you can load images on an authorized machine, push them internally, and let application hosts pull from that internal registry. Manage tags/digests and auth separately during this internal publish step.

### 3.3. Buildx `--load` is not `docker load -i`

The names look similar yet serve different intents:

- `docker buildx build --load ...`: **exports a build result** into the Docker image store.
- `docker image load -i image.tar`: **imports an existing image archive** into the Docker image store.

If an image was built by Buildx on another builder or with an exporter that did not load locally, you cannot run `docker image save` on a Docker Engine lacking that image. Select the right Buildx output (`--load`, `--push`, or archive exporter) before transfer.

## 4. Preflight: verify daemon, platform, and source image

Before saving, know **where the image will run**, not just which machine runs your CLI.

### 4.1. Check Docker context and daemon

```bash
docker context ls
docker version
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
```

`docker context ls` shows known Docker endpoints. `docker info` queries the selected daemon; on Docker Desktop, the Linux daemon may run inside a VM. If the CLI targets a remote daemon, images are read from **that daemon's image store**.

For example, an ARM64 laptop whose Docker context points to a Linux/AMD64 daemon will normally `docker pull` matching the daemon's defaults when `--platform` is omitted, **not necessarily matching the laptop's CPU**.

### 4.2. Inspect existing images and their architecture

```bash
docker image ls
docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  alpine:3.21

docker image inspect \
  --format 'tags={{json .RepoTags}} digests={{json .RepoDigests}}' \
  alpine:3.21
```

`.Id` is normally the SHA-256 of the image config; `.RepoDigests` holds registry digest references recorded by the image store. **Image ID is not synonymous with registry manifest/index digest.**

If the image is not present locally, pull it first or build it with Dockerfile/BuildKit and ensure output lands in the target image store before saving. If `inspect` reports `No such image`, do not proceed to save and guess the archive holds it.

### 4.3. Check which platforms the registry supports

On a machine with registry access and Buildx:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

This reveals which image index/manifests the registry advertises, listing `linux/amd64`, `linux/arm64`, or other variants alongside the top-level digest. It **does not download full image layers for execution**.

When the target is air-gapped, perform this inspection **before leaving the connected network** and record results in a transfer manifest. With only a mutable tag like `:prod` and no recorded digest, you cannot prove source and target match if the tag later moves.

### 4.4. Know the target platform before picking the image

Examples:

| Source | Target | Image to prepare |
| --- | --- | --- |
| AMD64 host | Linux/AMD64 Docker Engine | `linux/amd64` |
| AMD64 host | Linux/ARM64 Docker Engine | `linux/arm64`, even though source does not run native ARM64 |
| macOS ARM64 Docker Desktop | Linux/AMD64 server | `linux/amd64`; never assume local ARM64 image runs natively on the server |
| Linux host | Windows containers daemon | Compatible OS/version **Windows container image**, not a retagged Linux image |

For Windows containers, `os.version` and host/base compatibility matter; checking only `windows/amd64` is insufficient to guarantee execution.

**Security note:** Verify checksums/digests, signatures, provenance, and scan results before admitting images into an isolated environment. An air gap is a network boundary, not an automatic image authentication mechanism.

## 5. Preparing source images and choosing matching variants

### 5.1. Pull the right OS/architecture before saving

If the destination uses Linux/AMD64, even when the source Docker daemon is ARM64, you can explicitly request the AMD64 variant:

```bash
docker pull --platform linux/amd64 \
  docker.io/library/alpine:3.21
```

If the destination uses Linux/ARM64:

```bash
docker pull --platform linux/arm64 \
  docker.io/library/alpine:3.21
```

`docker pull --platform` only requests a **variant already published by the registry**. It does not compile ARM64 binaries into AMD64, create new manifests, or install emulators on the source machine.

After pulling, inspect the local platform:

```bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  docker.io/library/alpine:3.21
```

If the image store supports multiple platforms under one reference, inspecting without specifying a platform may read a default variant depending on API/tooling. Record pull results and use platform-aware inspection flags when supported. Never rely on an ambiguous inspect output to conclude an archive includes both AMD64 and ARM64.

### 5.2. Pin artifacts by registry digest before crossing the air gap

A tag like `team/api:prod` can be updated. For an auditable offline bundle, the workflow should:

1. Identify the approved tag/release and actual image index/manifest digest on the registry.
2. Check platforms inside the index and choose those needed by the target network.
3. Pull the exact reference and platform; record Image ID/config, OS/architecture, and child manifest digest where available.
4. Apply a **clear internal tag** for runtime convenience, while recording the original registry digest **outside the archive** in the transfer manifest.
5. Scan and verify provenance/signatures/SBOMs per policy prior to transport.

Syntax example using a verified digest:

```bash
# Replace <actual-digest> with a real registry checksum.
docker pull --platform linux/amd64 \
  registry.example.com/team/api@sha256:<actual-digest>
```

This is a **template**, not runnable verbatim with placeholders. The digest may belong to a multi-platform **index** or a single-platform **manifest**; verify which before using. If the reference points directly to an ARM64 manifest, `--platform linux/amd64` cannot manufacture an AMD64 manifest.

### 5.3. Use dedicated tags when saving

Images pulled by digest may lack human-friendly tags. In labs, you can add a local name:

```bash
docker pull --platform linux/amd64 alpine:3.21
docker image tag alpine:3.21 offline-transfer-lab:1.0
```

`docker image tag` neither builds nor pushes a new image; it creates a local reference. Saving `offline-transfer-lab:1.0` allows loading that lab name on the receiving host without colliding with tags used by other systems.

In production, tags require governance and never replace **digests/origin evidence**; identical tag names can still point to different content unless controlled.

## 6. Creating archives with `docker image save`

### 6.1. Saving a single image

Once the image exists in the source Docker Engine:

```bash
docker image save \
  -o offline-transfer-lab-1.0.tar \
  offline-transfer-lab:1.0
```

`-o` or `--output` sets the **output file**. Without this flag, Docker writes raw binary archive data to stdout; avoid dumping it onto a terminal or passing it through text-oriented pipelines.

When Docker CLI targets a remote daemon, image data is read from the **selected daemon**, while the `-o` file is written on the **CLI machine** using the CLI user's permissions and path. Know which host holds the file before transferring.

```bash
# Linux/macOS:
ls -lh offline-transfer-lab-1.0.tar
```

If export fails due to a missing image, full disk, missing write permissions, or lost daemon connection, never treat an empty or incomplete file as a valid artifact.

### 6.2. An archive can contain multiple images

```bash
# Assumes all references already exist in the local image store.
docker image save \
  -o approved-images.tar \
  offline-transfer-lab:1.0 \
  alpine:3.21
```

Archives can bundle multiple tags and deduplicate shared layers internally. Useful for delivering a Compose image set, though files grow larger and harder to inventory. In controlled workflows, **list exact tags explicitly**, avoiding saving unexpected extra tags by omitting `:tag` on a repository name.

### 6.3. Compressing files for transport

On Linux/macOS, you can create the tar first and compress separately:

```bash
docker image save -o offline-transfer-lab-1.0.tar \
  offline-transfer-lab:1.0

gzip -c offline-transfer-lab-1.0.tar \
  > offline-transfer-lab-1.0.tar.gz
```

Or use a binary pipeline in a POSIX shell:

```bash
docker image save offline-transfer-lab:1.0 \
  | gzip > offline-transfer-lab-1.0.tar.gz
```

**PowerShell 5.1 note:** Do not blindly copy the binary stdout pipeline/redirection above, as certain stdout handling mechanisms can alter bytes. Use `docker image save -o filename.tar` plus a binary-safe compression tool, and test `docker image load` on a test Docker Engine before handoff.

Uncompressed `.tar` offers the widest compatibility. If using `.tar.gz` or other compression formats, verify that the target CLI/daemon version supports loading compressed archives directly.

### 6.4. Selecting platform on save, if supported by tooling

Some Docker CLI/daemon versions provide a `--platform` flag for `docker image save`:

```bash
# Run only if `docker image save --help` lists --platform
# and the image store already holds the linux/amd64 variant.
docker image save --platform linux/amd64 \
  -o offline-amd64.tar \
  alpine:3.21
```

Without `--platform`, save normally exports whichever platform variants **already exist in the image store** for the requested references; it does not auto-pull all platforms from the registry. If the target variant is missing locally, the command may report a missing platform.

**Do not confuse:** `docker image save --platform linux/amd64` **does not convert** ARM64 binaries into AMD64. It only filters/selects existing variants. On versions lacking this flag, pull the exact platform beforehand and verify the image store, or use an appropriate exporter/build pipeline.

### 6.5. Archives do not replace registry evidence

Image archives restore **config, layers, and tags**. They are not complete backups of registry metadata, signatures via OCI referrers, SBOMs, vulnerability reports, attestations, or repository permissions.

After `docker image load`, `RepoDigests` may differ, be absent, or be empty compared to the source depending on format/version; **do not treat this alone as proof the archive was tampered with**. In an external transfer manifest, record source repository, index/manifest digest, platform, Image ID, file checksum, build ID, signatures, and test evidence.

Never substitute **the SHA-256 of a tar file** for an **OCI manifest digest**. They hash two different objects; repacking or recompressing a tar changes the archive checksum even when image configs/layers inside remain unchanged.

## 7. Transferring offline archives with integrity verification

### 7.1. Compute checksum at the source

```bash
# Linux/macOS:
sha256sum offline-transfer-lab-1.0.tar
```

In PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\offline-transfer-lab-1.0.tar
```

Record the output in the handoff sheet. When transferring `.tar.gz`, compute the checksum **of the exact compressed file transferred**—never compare an uncompressed tar checksum against a compressed archive.

### 7.2. Transfer via an approved channel

Minimum workflow:

1. Confirm **image source, digest, and platform** are approved.
2. Scan the archive and transfer media/channel per security policy.
3. Record SHA-256 checksum, byte size, export timestamp, sender, and destination.
4. Transfer the archive and evidence/approvals over trusted channels, separated from single-point tampering risks where required.
5. At the destination, recompute the received file's checksum and **compare before loading**.
6. Keep transfer records, versions, and a recall plan if risks are later discovered.

Checksums detect file corruption or tampering, yet if an attacker can replace **both the file and an unauthenticated checksum**, the checksum alone proves nothing about origin. Pair with signatures and authenticated transfer channels matching your organization's threat model.

### 7.3. Verify disk space

Archives can be large, and the target Docker Engine needs space for unpacked layers after loading—never size capacity solely from `.tar.gz` compressed sizes.

```bash
# Linux:
df -h .
docker info --format 'Docker root={{.DockerRootDir}}'
```

`DockerRootDir` shows the daemon's data directory; Docker Desktop may place it inside a VM. Never bulk-delete caches, images, or volumes just to make room: inspect active objects and retention policies first.

If a file is truncated or disk fills up, `load` may fail. Confirm handoff success only after checksum verification, load, and image inspection all pass.

## 8. Loading archives into the target Docker Engine

### 8.1. Preflight and avoiding overwriting existing tags

```bash
docker context ls
docker version
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
docker image ls
```

Verify daemon OS/architecture matches the prepared platform. Inventory existing tags; `docker image load` can import a tag colliding with an existing name, altering **local tag references**. On production hosts, test archives on a separate staging daemon and govern release tags prior to import.

### 8.2. Loading from a tar file

```bash
docker image load -i offline-transfer-lab-1.0.tar
```

`-i`/`--input` reads the file on the CLI host and imports it into the **connected daemon**. Output generally reports loaded images/tags, though formatting varies across CLI/Engine versions.

### 8.3. Loading compressed files

If target Docker CLI/daemon supports gzip archives:

```bash
docker image load -i offline-transfer-lab-1.0.tar.gz
```

If compatibility is uncertain, decompress to `.tar` using OS binary-safe file tools and import with `docker image load -i ...tar`. Never pass binary files through text pipelines.

### 8.4. Selecting platform on load, if supported

On versions supporting `--platform` for `docker image load`:

```bash
# Run only if `docker image load --help` lists --platform
# and the archive contains the linux/amd64 variant.
docker image load --platform linux/amd64 \
  -i approved-images.tar
```

This flag selects a variant **already inside the archive**; it cannot create a missing manifest if the image is ARM64-only. For single-variant archives already matching the target, specifying `--platform` on load is unnecessary.

### 8.5. Verifying metadata after load

```bash
docker image ls

docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  offline-transfer-lab:1.0

docker image inspect \
  --format 'cmd={{json .Config.Cmd}} entrypoint={{json .Config.Entrypoint}} user={{.Config.User}}' \
  offline-transfer-lab:1.0
```

If source and destination hold **the same image config**, the Image ID for that variant must match. Also verify OS/architecture, tag, default commands, and user. `load` exiting 0 does not guarantee the image is the right release/platform.

### 8.6. Smoke test when runtime is compatible

On a Linux/AMD64 host or machine with compatible AMD64 execution:

```bash
docker run --rm --platform linux/amd64 \
  offline-transfer-lab:1.0 \
  cat /etc/alpine-release
```

On native ARM64 destinations, switch to `linux/arm64` only when the archive holds that variant. Pulling/loading an AMD64 image on ARM64 **can succeed** yet running fails without emulation. For real services, also verify `ENTRYPOINT`, dependencies, configs, secrets, networks, volumes, healthchecks, and permissions.

**No online registry is needed** to run an image loaded with all layers, provided the app has no external service dependencies. Still, a real service may need databases, queues, DNS, or storage; being offline from a registry does not mean offline from all dependencies.

## 9. Hard case: multiple platforms of one image in a single archive

### 9.1. Distinguishing tag, image ID, manifest digest, and platform

A repository tag may point to an **OCI image index** holding manifests for `linux/amd64` and `linux/arm64`. However, an image archive stores only the variants the source **had locally and chose to export**.

```mermaid
flowchart TD
    Remote["Registry: repo:1.0\nOCI index digest D"] --> M1["Manifest AMD64"]
    Remote --> M2["Manifest ARM64"]
    M1 --> Pull1["Source pulls AMD64"]
    M2 --> Pull2["Source pulls ARM64"]
    Pull1 --> Store["Source Docker image store"]
    Pull2 --> Store
    Store --> Save{"docker image save\nall or --platform"}
    Save --> Archive["Generated archive"]
    Archive --> Load["Docker image load\ndefault or --platform"]
    Load --> Dest["Target image store"]
```

Key point: **a multi-platform index on the registry does not guarantee an archive contains multiple platforms**. If the source host only pulled AMD64 into a classic image store, saving that tag usually captures only that stored variant. With an image store supporting multiple platforms, multiple variants can be stored and exported together. Newer `--platform` flags filter/select existing variants rather than creating them.

### 9.2. A source host does not need to execute every image it packages

An AMD64 source machine can pull ARM64 blobs and package them into an archive for an ARM64 server without having an emulator, because **pull/save** manipulate data without running image binaries.

Conversely, **runtime testing** ARM64 on an AMD64 source requires an ARM64 runner, proper emulator, or cross-architecture setup. Never equate "pull/save succeeded" with "the application was tested on that platform."

### 9.3. When one archive is needed for both AMD64 and ARM64

The workflow should be:

1. Verify the registry index includes both manifests using `docker buildx imagetools inspect`.
2. Choose a Docker image store or exporter method **capable of retaining/exporting multiple platforms**.
3. Pull/build required variants; never assume a second pull automatically preserves the first pull's variant unless your image store supports it.
4. Save the archive and verify exported contents against actual present platforms.
5. Test loading in matching test environments or with supported platform-selection flags.
6. Record the index digest, child manifest digests, image IDs, and archive checksum in the handoff manifest.

If infrastructure cannot reliably produce multi-platform archives, the simpler, safer approach is **creating one dedicated archive for AMD64 and one for ARM64**, naming files and target platforms explicitly. Never load both archives under the exact same tag on one daemon expecting both variants to coexist unless verified.

### 9.4. What must NOT be inferred from `--platform`

| Misconception | Reality |
| --- | --- |
| `docker save --platform linux/arm64` recompiles binaries | Flag only selects an **already present** variant |
| `docker load --platform linux/amd64` converts ARM64 into AMD64 | No; the archive must **already contain** the AMD64 variant |
| `docker run --platform linux/amd64` suffices on an ARM64 host | Runtime also needs ability to execute AMD64 binaries |
| Identical index digest means every platform has identical Image ID | Image configs across platforms can have different Image IDs |
| Pulling a tag online then saving exports the whole index | Archives typically contain only variants supported and stored locally |
| Empty `RepoDigests` after load means the image was altered | `RepoDigests` is not guaranteed preserved across save/load; verify Image ID + checksums and provenance |

## 10. Complete lab: simulating offline image transfer on one host

This lab simulates **source host** and **destination host** roles on a single Docker Engine to verify the `save/load` pair. In real systems, these steps run on **two separate hosts/daemons**, and the tar file crosses via an authorized channel.

**Prerequisites:** Docker Engine permitted to pull `alpine:3.21`, sufficient disk space, and image tag `offline-transfer-lab:1.0` unused by other apps. Delete only **self-created lab tags**, never images in active use.

### Step 1 — Identify the platform to prepare

```bash
docker context ls
docker info --format 'os={{.OSType}} arch={{.Architecture}}'

# In this lab, choose Linux/AMD64 as an example.
docker pull --platform linux/amd64 alpine:3.21
```

If your actual Docker host is ARM64 and you want a **native smoke test**, replace `linux/amd64` with `linux/arm64` in platform-selection steps. Confirm the registry provides that variant first.

### Step 2 — Apply a dedicated tag and record source Image ID

```bash
docker image tag alpine:3.21 offline-transfer-lab:1.0

docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  offline-transfer-lab:1.0

docker image inspect \
  --format 'tags={{json .RepoTags}} digests={{json .RepoDigests}}' \
  offline-transfer-lab:1.0
```

Record the actual Image ID and platform in your lab notes. Both `alpine:3.21` and `offline-transfer-lab:1.0` point to the same image config at tagging time.

### Step 3 — Export the image to tar

```bash
docker image save -o offline-transfer-lab-1.0.tar \
  offline-transfer-lab:1.0
```

Export only the lab tag without touching system tags. The tar file is written in the **Docker CLI** working directory.

### Step 4 — Compute the file checksum

```bash
# Linux/macOS:
sha256sum offline-transfer-lab-1.0.tar
```

Record the checksum and file size. Across two real hosts, run this at the source and re-compute at the destination after copying. Match checksums to catch corruption or tampering in transit.

### Step 5 — Remove only the lab tag to simulate a clean destination

Only on a **lab machine**, and only when no important container uses the lab tag:

```bash
docker image rm offline-transfer-lab:1.0

# The original reference may still exist.
docker image inspect --format '{{.Id}}' alpine:3.21
```

`docker image rm offline-transfer-lab:1.0` removes the self-created alias rather than deleting all image layers. If containers reference the tag, **do not force removal**; use a second lab Docker Engine/VM to test loading instead.

### Step 6 — Reload the exported tar

```bash
docker image load -i offline-transfer-lab-1.0.tar

docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  offline-transfer-lab:1.0
```

Compare Image ID and OS/architecture with Step 2. On a successful round-trip with identical image config, Image IDs match. Do not require `RepoDigests` after load to mirror source registry metadata.

### Step 7 — Smoke test if platform matches runtime

If you selected the Docker Engine's native variant:

```bash
docker run --rm \
  offline-transfer-lab:1.0 \
  sh -c 'echo "image loaded"; cat /etc/alpine-release'
```

Do not run if the variant mismatches your runtime without an appropriate emulator; the lab still completes via metadata checks. Testing requires no registry connectivity once the image is loaded completely.

### Step 8 — Clean up only lab objects

```bash
docker image rm offline-transfer-lab:1.0
```

`offline-transfer-lab-1.0.tar` lives outside the Docker image store; delete it with host file commands once sure it is no longer needed. Do not delete `alpine:3.21` if other exercises or apps use it.

### Splitting back across two hosts in real deployments

| Connected source host | Air-gapped target host |
| --- | --- |
| Inspect registry index/digest | Verify daemon OS/architecture |
| Pull right platform and scan | Receive approval/checksum metadata |
| Tag release and save archive | Receive tar via approved channel |
| Compute checksum and write handoff sheet | Recompute checksum before loading |
| Transfer archive + metadata | Load into selected Docker Engine |
| Retain release copy/evidence | Inspect Image ID, platform, smoke test |

These are **two separate trust zones**. Never point a single Docker context at both and assume you crossed an air gap properly.

## 11. Using loaded images with Compose or an internal registry

### 11.1. Compose can use local images without pulling from the Internet

Example `compose.yaml` for a short check:

```yaml
services:
  alpine-check:
    image: offline-transfer-lab:1.0
    pull_policy: never
    command: ["cat", "/etc/alpine-release"]
```

`pull_policy: never` instructs Compose to use only locally available images on Compose versions supporting this option, avoiding unintended registry pulls in isolated networks.

```bash
docker compose config
docker compose run --rm alpine-check
```

This creates a one-off container that exits, **not a long-running service**. If an older Compose CLI lacks `pull_policy`, verify compatibility and disable pulling per your version's support. Across multiple hosts, each host needs the image in its own daemon or access to an approved internal registry.

**Note:** Image names in Compose must **match the loaded tags**. If Compose specifies `registry.example.com/team/api:1.0` yet the archive restored `offline-transfer-lab:1.0`, Docker may report image not found or try pulling if allowed. Manage names/versions carefully instead of relying on implicit Image ID matches.

### 11.2. Loading does not publish to an internal registry

If an enterprise operates a registry inside the air-gapped network, the workflow can be:

1. Load the image on a machine authorized to **push to the internal registry**.
2. Tag with the internal registry/repository name.
3. Push over the approved internal network.
4. Other nodes pull using the **name and digest published by the internal registry**, following organizational auth and TLS policies.

**Illustrative syntax; do not run without a real registry and push rights**:

```bash
docker image tag offline-transfer-lab:1.0 \
  registry.internal.example:5000/team/alpine-lab:1.0

docker image push \
  registry.internal.example:5000/team/alpine-lab:1.0
```

`registry.internal.example:5000` is a dummy endpoint; your organization supplies the real registry, CA/certificates, access controls, and trust policies. Never disable TLS verification or enable insecure registries casually to bypass connection errors.

Pushing to an internal registry may compute or publish a **manifest digest on that registry**; never assume all source digest metadata survives save/load/retag/push verbatim. Record the final published artifact's digest if deploying with digest pinning.

### 11.3. Docker run/Compose only consumes images, not app data migration

`docker image load` does not restore databases, named volumes, bind mounts, networks, or workload secrets. Air-gapped deployments need separate procedures for:

- Persistent data and backup/restore.
- Config/env/secrets managed outside images.
- Images for **every dependent service** required at startup, including sidecars/agents.
- DNS, networking, certificates, ports, and security policies.
- Runtime healthchecks, rollbacks, and schema version control.

A container built from the exact right image yet missing volumes or secrets can still crash on startup. Never hack `CMD`/`ENTRYPOINT` or force infinite restarts before checking dependencies.

## 12. Security, integrity, and traceability of offline packages

### 12.1. Checking the right hash types

An air-gapped image bundle involves three layers of identifiers:

| Information | What object is hashed? | Used for |
| --- | --- | --- |
| SHA-256 of `offline-images.tar` | **All bytes of the archive file** | Detecting file corruption/modification during transit |
| Image ID `sha256:...` | **Image configuration JSON** | Matching loaded image config against source |
| `repository@sha256:...` | **Image manifest or OCI index** on registry | Pinning published artifacts, verifying variants/releases |

These values **do not need to match and usually differ**. Archive hashes also depend on tar packing/compression; manifest/image config hashes identify content objects within the image model.

Never claim "file checksum matches so the image is approved" without a record binding that checksum to an approved release/artifact and an authenticated verification mechanism.

### 12.2. Transferring evidence, not just the tar file

A production handoff bundle should include or reliably link to:

- **Source:** registry/repository, tag, verified index/manifest digest.
- **Platforms:** OS, architecture, variant, and exact images needed per target host.
- **Contents:** list of images and per-platform Image IDs, archive size, file checksum.
- **Build provenance:** source commit, build pipeline, builder, approval timestamp.
- **Security:** SBOM, scan/policy results, signatures or attestations, and verification state.
- **Operations:** sender/receiver, transfer date, run instructions, smoke tests, fallback, and rollback.
- **Availability:** storage location for older archives and retention policies for incident recovery.

Registry-linked signatures or provenance do not materialize automatically from `docker image load`. When verification is required inside air-gapped zones, transfer the evidence and managed trust roots/public keys as well, and verify with organization-approved tools and policies.

### 12.3. Archives remain untrusted data until verified

An image can carry malicious binaries or flawed dependencies even with a valid checksum. Unknown-origin tar files can pose parsing/loading risks, and loaded images could be launched with excessive privileges by mistake. Safeguards:

1. Accept images/archives only from authorized sources with documented approval.
2. Verify checksums over a trusted channel; check signatures/provenance if policy demands.
3. Scan images and store SBOMs/vulnerability assessments while still in an environment with up-to-date feeds.
4. Use an isolated staging daemon for test loading and smoke tests whenever possible.
5. Never run untrusted images with `--privileged`, mounted Docker sockets, or sensitive host bind mounts.
6. Protect archives in transit and storage with access controls and encryption as required. **Checksums do not provide content security.**
7. Maintain a patch release cadence even offline; an air gap does not eliminate newly discovered CVEs post-deployment.

### 12.4. Do not confuse image metadata with application secrets

`docker image save` carries `ENV`, image history, `COPY`ed files, and build layers. If a Dockerfile placed passwords/tokens into `ENV` or baked secrets into layers, those secrets **can travel inside the archive**. Removing a file in a subsequent layer does not reliably scrub bytes from earlier layers.

Use BuildKit secrets for build steps needing credentials, manage runtime secrets through approved mechanisms, and inspect images before sharing. Never treat `ARG`/`ENV` as a secure secret store.

## 13. Troubleshooting save, transfer, and load errors

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `No such image` on save | Tag/ID absent in connected daemon | Check `docker context ls`, `docker image ls`, and pull/build right image |
| Image exists on host A, save via CLI targeting host B misses it | Different Docker context/daemon | Confirm source endpoint; do not assume local CLI machine |
| Save fails to write file | Missing directory permissions, full disk, wrong path | Check path/permissions/disk space on the CLI host |
| Unusually small archive or load says `unexpected EOF` | File truncated in transit or corrupted archive | Compare SHA-256, check byte size, recreate and re-transfer |
| `invalid tar header` or `invalid tar` | Not a Docker save archive, corrupted, or wrong exporter/format | Check how archive was produced; use matching import tool |
| Load fails with `no space left on device` | Docker data root or target filesystem out of space | Check Docker daemon disk; never prune unrelated data out of scope |
| `--platform` flag rejected on save/load | Current CLI/daemon lacks support | Check `docker image save --help`/`load --help`; pick compatible flow |
| `requested platform ... not found` | Image store/archive lacks requested variant | Inspect registry index, pull right platform, verify archive |
| Loaded with `RepoDigests=[]` | Archive does not preserve full registry digest metadata | Compare file checksum, Image ID, and digest/approval records |
| Loaded tag points to unexpected content | Archive collided with tag name or uninventoried handoff | Inventory tags before load, use distinct release names, check Image ID |
| `docker run` fails with `exec format error` | Image/binary mismatches CPU/OS, or lacks compatible runtime | Check `.Os`/`.Architecture`, ELF/entrypoint, native runtime/emulation |
| Docker Compose tries pulling despite loading | Image name differs from local tag, pull policy, or wrong daemon | `docker image ls`, `docker compose config`, check service image and context |
| Container starts then fails config | Missing env, secret, volume, database, port, or network | Inspect `docker logs`, `docker inspect`, and deployment config |
| Internal registry lacks newly loaded image | Loaded to Docker daemon, **not yet pushed to registry** | Tag for internal registry and push with auth/TLS, then record new digest |
| Auth/TLS error when publishing internally | Wrong credentials, CA trust, hostname, or firewall | Fix registry config and certificates; never lower security blindly |
| Two hosts have different Image IDs for same release | Different multi-platform configs or genuinely different images | Compare index digests, child manifests/platforms, and archive metadata |

### 13.1. Sequential diagnostic workflow

**Step 1 — Identify the right Docker daemon and image:**

```bash
docker context ls
docker version
docker image ls
docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  IMAGE_NAME
```

Replace `IMAGE_NAME` with an existing reference. If `inspect` reports missing image, revisit pull/build/load before trying to run containers.

**Step 2 — Inspect the transferred file:**

```bash
# Linux/macOS:
ls -lh approved-images.tar
sha256sum approved-images.tar
```

Compare checksums against the handoff sheet. In PowerShell, use `Get-FileHash -Algorithm SHA256`. Never replace a file with a newly generated archive under the same name without updating checksums and release records.

**Step 3 — Check format, platform, and capacity:** verify the archive was produced by `docker image save`, the target daemon OS/architecture matches, the store/archive holds the needed variant, and Docker data root has enough space.

**Step 4 — Test loading in an authorized environment and inspect metadata:**

```bash
docker image load -i approved-images.tar

docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  IMAGE_NAME
```

Replace `IMAGE_NAME` with the actual tag restored by the archive. Never assume the tar filename equals the image name: one archive can hold multiple images and tags.

**Step 5 — Smoke test and observe:** only run images when the runtime supports their platform; inspect logs/exit codes/health and dependencies. Errors occurring after startup are not necessarily `save/load` bugs.

### 13.2. Things NOT to do as "quick fixes"

- **Never** add `--privileged` just because an offline container fails to run.
- **Never** disable TLS verification on an internal registry to dodge certificate errors.
- **Never** wipe caches/volumes/images wholesale just to clear space for one archive.
- **Never** spoof an `arm64` tag onto an AMD64 binary pretending it creates a new variant.
- **Never** treat the tar's SHA-256 as a manifest digest to pull via `repository@<tar-checksum>`.
- **Never** treat a matching file checksum as sufficient reason to skip scans/signatures/provenance.

## 14. Scenario exercises, self-check questions, and checklist

### 14.1. Scenario A — AMD64 source, offline ARM64 target

The artifact preparation machine runs Linux/AMD64; the air-gapped server runs Linux/ARM64. A public registry hosts an image index with both AMD64 and ARM64.

Describe each step: inspect index, pull ARM64 on the source despite lacking native ARM64 execution, save the stored variant, compute checksum, transfer file, load on the ARM64 daemon, verify `.Architecture`, and run a smoke test. Explain why **the source host does not need to run ARM64 binaries just to save**, yet runtime testing must occur on an appropriate environment.

### 14.2. Scenario B — Load succeeds yet Compose tries accessing a registry

The archive contains `offline-transfer-lab:1.0`, while Compose declares `registry.example.com/team/api:1.0`. The destination has no Internet.

Identify potential causes: tag mismatch, service pull policy, Docker context pointing elsewhere, or image not yet loaded. Propose proper planned tagging (without altering image contents) and appropriate pull policy, then inspect `docker compose config`.

### 14.3. Scenario C — Same image yet empty `RepoDigests`

The source recorded registry index digest D and Image ID C. After save/load, the destination has the same Image ID C yet `RepoDigests=[]`.

Can you conclude the file is corrupted? **Insufficient basis.** Compare source/destination archive checksums, inspect the variant's config/Image ID, and cross-check manifest/index digest records, signatures, and export/import logs. `RepoDigests` is not guaranteed restored verbatim across save/load.

### 14.4. Scenario D — One archive, two architectures

A team wants to transfer **one** tar file for both AMD64 and ARM64 hosts. The source host uses an image store that does not conveniently retain two variants under one tag.

Compare two options: (a) switch to a multi-platform-capable image store/exporter and verify the archive holds both variants; (b) produce two separate archives with explicit filenames and handoff manifests per platform. Why does simply running `docker image save -o all.tar repo:tag` not prove the file holds every variant from the registry?

### 14.5. Self-check questions

1. Do `docker image save` and `docker image load` operate on images or containers?
2. Why are `docker container export`/`docker image import` a poor replacement for `save/load` in deployments?
3. Does a `docker image save` archive include named volumes, container networks, and runtime secrets?
4. When Docker CLI connects to a remote daemon, where are the source image read from and the tar file written to?
5. Why must you know the **target daemon's** OS/architecture before creating an archive?
6. Does `docker pull --platform linux/arm64` run ARM64 binaries on the source machine?
7. What does `docker image save --platform` do and not do?
8. Can `docker image load --platform` generate a manifest missing from the archive?
9. How do registry manifest/index digests differ from tar SHA-256 hashes in terms of hashed objects?
10. Why must tar checksums be authenticated over a trusted channel to defend against intentional substitution?
11. Why can `RepoDigests` differ or be empty after loading while Image ID still matches?
12. If an image contains ARM64 binaries, what is required to run it on AMD64?
13. Why doesn't `docker image load` automatically publish images to an internal registry?
14. How can Compose use loaded images without pulling from a registry?
15. Which checks must supplement file checksums before admitting images into a secure network?
16. Why can a successfully loaded image still lack libraries, config, permissions, or data needed to run an app?

### 14.6. Offline image handoff checklist

- [ ] Confirmed approved source registry, repository, release tag, and digest.
- [ ] Verified index/manifest contains required OS/architecture/variant platforms.
- [ ] Identified Docker contexts and source/destination daemons.
- [ ] Pulled or built exact variants; verified Image ID/config and platform.
- [ ] Inventoried all images/tags to transfer, including stack dependencies.
- [ ] Created archive via `docker image save`; checked `--platform` support if used.
- [ ] Computed checksum of exact transferred archive file; protected evidence/checksum.
- [ ] Obtained SBOM, scan, signature/provenance, and approval per policy.
- [ ] Verified sufficient disk space for archive and target Docker data root.
- [ ] Matched checksum after receipt before loading.
- [ ] Checked local tag collisions and pull policy on destination.
- [ ] Loaded into target daemon and verified tag, Image ID, OS/architecture, config.
- [ ] Ran smoke test on compatible platform; inspected logs and health.
- [ ] Managed volumes, secrets, networks, dependencies, and rollbacks **outside** the image.
- [ ] Logged handoff/deployment and maintained a plan for CVE/new release updates.

**Key takeaway:** `docker image save/load` transfers **image configs, layers, and tags** via files when an online registry is unavailable. Select the right platform by inspecting registry indexes/manifests and pulling needed variants beforehand; `--platform` on save/load (where supported) only **selects existing data**, never converting binary architectures. A secure air-gapped workflow requires **file checksums, artifact digests, origin evidence, Image ID/platform verification, and runtime tests**, alongside separate management of data and internal registries.
