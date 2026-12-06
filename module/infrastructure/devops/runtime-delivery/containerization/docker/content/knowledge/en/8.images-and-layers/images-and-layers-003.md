# How Image ID, Tag, and Digest Differ

## 1. Why Does a Docker Image Have Multiple Identifiers?

A team deploys an application from `registry.example.com/team/api:prod`. The following week, the `:prod` name stays the same, yet the application build is different. On the Docker host, `docker image inspect` displays one `sha256:...` string; in the registry, a different SHA-256 string appears. This can be completely normal: **tag, Image ID, and digest identify different objects**.

In the **Images and Layers** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, understanding these three concepts is foundational for Docker Engine, packaging with Dockerfile/BuildKit, managing filesystem layers, distributing via registries, deploying with Compose, and supply-chain security.

- A **Tag** is a human-readable reference name, such as `nginx:alpine` or `team/api:1.4.2`. A tag can be repointed to new content.
- **Image ID** identifies the **image configuration** (config JSON) of an image, typically in the form `sha256:<64 hex characters>`. Docker uses it to identify an image in the local image store.
- A **Digest** in `repository@sha256:...` is typically the hash of the **image manifest** or **image index** on the registry, used to pin artifact content.

After this lesson, you will be able to read and explain all three values via the CLI, understand why they differ, handle multi-platform image scenarios, and select reliable references for CI/CD, deployment, auditing, and rollback.

> Strings with placeholders such as `<64 hex characters>` are illustrative notation only; they are not valid digests to pass literally into the Docker CLI. The hands-on assumes a reachable Docker Engine with permission to pull public images.

## 2. Comparing the Three Types of Identifiers

| Criterion | Tag | Image ID | Registry Digest |
| --- | --- | --- | --- |
| Example | `alpine:3.21` | `sha256:abc...` | `alpine@sha256:def...` |
| Identifies | Repository/image reference name | **Image config** JSON content | **Manifest** or **image index** content |
| Mutable? | **Yes**: a tag can point to a new image | If config content changes, hash must change | If manifest/index content changes, digest must change |
| Viewed via Docker CLI | `docker image ls`, `.RepoTags` | IMAGE ID, `.Id` in inspect | `docker pull`, `.RepoDigests`, `image ls --digests` |
| Best suited for | Naming versions and release channels | Comparing local image configs | Pinning published artifacts, auditing, deployment |
| Limitation | Same name may be a different build | Not a manifest reference for pulling from a registry | Does not itself verify creator or safety |

In the table, `abc...` and `def...` are abbreviations, not valid checksums. Docker normally truncates the **IMAGE ID** column when displaying it; use `docker image inspect --format '{{.Id}}'` to view the full value before comparing.

## 3. Image Structure: Manifest, Config, and Layers

Under the OCI/Docker format, an image for a specific platform has three key types of data:

1. **Image manifest**: a JSON document describing the config and the list of layer blobs via digest, size, and media type.
2. **Image config**: JSON containing `Env`, `Cmd`, `Entrypoint`, `User`, `WorkingDir`, OS/architecture, build history, and `rootfs.diff_ids`.
3. **Filesystem layer blobs**: layered filesystem content, typically transferred through a registry in compressed form. The runtime combines these layers with a container's own writable layer.

A repository can also publish an **image index/manifest list** to group multiple platform manifests, such as `linux/amd64` and `linux/arm64`.

```mermaid
flowchart TD
    Tag["repository:tag\nMutable name"] --> Index{"Registry object"}
    Index -->|Multi-platform| List["OCI image index\nIndex digest"]
    Index -->|Single-platform| ManifestA["Manifest AMD64\nManifest digest"]
    List --> ManifestA
    List --> ManifestB["Manifest ARM64\nDifferent digest"]
    ManifestA --> ConfigA["Config JSON AMD64\nDigest = Image ID"]
    ManifestA --> LayersA["Compressed layer blobs\nSeparate digests"]
    ManifestB --> ConfigB["Config JSON ARM64\nDigest = Image ID"]
    ManifestB --> LayersB["Compressed layer blobs\nSeparate digests"]
```

**Key takeaway:** not every `sha256:...` is computed over the same content. A manifest digest is the hash of the **manifest JSON**, an Image ID is the hash of the **config JSON**, and a layer digest inside a manifest is usually the hash of the **compressed blob**.

Abbreviated manifest structure example:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:<config-digest>",
    "size": 1800
  },
  "layers": [{
    "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
    "digest": "sha256:<compressed-layer-digest>",
    "size": 600000
  }]
}
```

This example is **not valid for pushing** because it uses placeholder digests. It helps you see that the manifest **references** the config and layers while the manifest itself also has its own digest.

The image config stores `rootfs.diff_ids`, which are checksums of the **uncompressed** layer content. They generally differ from the compressed layer blob digests in the manifest. `docker image inspect --format '{{json .RootFS.Layers}}'` displays these DiffIDs; do not compare them directly against the manifest's layer digests.

Also remember: some Dockerfile instructions such as `ENV`, `USER`, or `CMD` can change the config without creating a new filesystem layer. Changing the config can change the Image ID even though filesystem data is identical. Changing a tag, by contrast, modifies neither config nor layers.

## 4. Image ID: Identifying Config Content

### 4.1. Observing the Local Image ID

```bash
docker pull alpine:3.21

# Docker shortens the IMAGE ID column when displaying.
docker image ls alpine

# Full value.
docker image inspect --format '{{.Id}}' alpine:3.21
```

The full value typically looks like:

```text
sha256:<64-hex-character-config-digest>
```

An image can have multiple tags with **the same Image ID**. Try creating two local references:

```bash
docker image tag alpine:3.21 image-identity-lab:dev
docker image tag alpine:3.21 image-identity-lab:qa

docker image inspect --format '{{.Id}}' image-identity-lab:dev
docker image inspect --format '{{.Id}}' image-identity-lab:qa
docker image ls image-identity-lab
```

Both inspect commands return the same Image ID because `docker image tag` only assigns an additional name to an existing image; it does not build extra layers and does not automatically push the image to a registry.

Clean up the lab tags:

```bash
docker image rm image-identity-lab:dev
docker image rm image-identity-lab:qa
```

Removing a tag does not necessarily remove the image/layers because `alpine:3.21` and other references may still use them. Do not run `docker image prune -a` to clean up the lab because that command can affect other images.

### 4.2. Image ID Differs from Container ID

One image can create multiple containers with **different Container IDs**:

```bash
docker create --name imageid-a alpine:3.21 sleep 60
docker create --name imageid-b alpine:3.21 sleep 60

docker inspect --format \
  'container={{.Id}} image={{.Image}}' imageid-a

docker inspect --format \
  'container={{.Id}} image={{.Image}}' imageid-b

docker rm imageid-a imageid-b
```

`.Id` of the two containers differs; `.Image` is normally the same Image ID of the base image. Containers have their own lifecycle, writable layer, and runtime config. Do not use a **Container ID** as a release image identifier.

### 4.3. When to Use Image ID?

Image ID is useful for comparing two tags **on the same host**, identifying the image config a container was created from, detecting post-build metadata changes, or investigating the local image store. However, Image ID does not include a repository name and is not itself a manifest/index digest, so it is not the standard choice for another host to pull a new image from a registry.

## 5. Tag: Readable Name That Can Move

Familiar reference syntax:

```text
[registry[:port]/][namespace/]repository[:tag]
```

Examples: `nginx:alpine`, `alpine:3.21`, `registry.example.com/team/api:1.4.2`, `registry.example.com/team/api:prod`.

A tag like `1.4.2` or `prod` carries whatever meaning the release team assigns; Docker does not automatically guarantee that a tag is immutable or maps to a specific source code version.

### 5.1. `latest` Is Not "The Latest Version"

`docker pull alpine` normally equates to requesting tag `alpine:latest`. Docker does not scan every tag and pick the highest version number. `latest` can be updated just like any other tag; it proves neither freshness, stability, nor safety.

### 5.2. Same Tag, Different Artifacts at Two Points in Time

| Time | Image Name | Object Attached by Registry |
| --- | --- | --- |
| Monday | `team/api:prod` | Build A |
| Tuesday | `team/api:prod` | Build B |
| Wednesday | `team/api:prod` | Build B, though a host that has not re-pulled may still hold A |

`docker pull repo:tag` can update a local tag to match current registry content. `docker run repo:tag` may use a locally cached image depending on pull policy, often without querying the registry again when the image already exists locally.

```bash
# Require checking/pulling from the registry before running the lab image.
docker run --rm --pull=always alpine:3.21 cat /etc/alpine-release
```

`--pull=always` does not make a tag immutable; it only affects how Docker resolves the image at run time.

### 5.3. Changing a Tag Does Not Automatically Update Containers

An already-created container continues using the image/config from when it was created, even if the local tag is reassigned to a new image. `docker restart` does not rebuild or update the image. Deploying a new version requires creating a new container from the appropriate artifact, preserving volumes and necessary configuration, and verifying operation. In Compose, `docker compose restart` likewise does not replace a deploy/recreate of containers with a new image.

## 6. Digest: Referencing Manifest/Index Content on a Registry

A digest-pinned reference has the form:

```text
registry.example.com/team/api@sha256:<64-hex>
```

In the common case, the string after `@` identifies the **manifest** or **image index** served by the registry. How to distinguish them:

```text
Image ID           = sha256( image config JSON )
Manifest digest    = sha256( manifest JSON bytes )
Image index digest = sha256( image index JSON bytes )
Layer blob digest  = sha256( compressed layer content )
RootFS DiffID      = sha256( uncompressed layer content )
```

Because the hashed objects differ, **Image ID does not have to equal the registry digest**. Do not construct `repo@<image-id>` yourself and assume it is a pullable manifest digest.

### 6.1. Viewing RepoDigests

```bash
docker pull alpine:3.21

docker image inspect --format '{{.Id}}' alpine:3.21
docker image inspect --format '{{json .RepoTags}}' alpine:3.21
docker image inspect --format '{{json .RepoDigests}}' alpine:3.21
docker image ls --digests alpine
```

`.RepoDigests` holds the `repository@sha256:...` references recorded by Docker. A newly locally built image may show `RepoDigests=[]` and `docker image ls --digests` may show `<none>` in the DIGEST column. **That does not mean the image lacks an Image ID or cannot run.**

When `docker pull` prints `Digest: sha256:...`, this value typically identifies the manifest/index object fetched from the registry. To tell whether it is a multi-platform index or a single manifest, inspect the registry metadata.

### 6.2. Mutable Tags and Immutable Digests

Suppose `team/api:prod` initially points to digest D1, and is later switched to D2:

- `team/api:prod` now points to D2.
- `team/api@sha256:D1` still identifies the old content, **provided the registry retains it and permits retrieval**.
- `team/api@sha256:D2` identifies the new content.
- Containers currently running from D1 do not automatically switch to D2.

Digest pinning identifies the artifact, but it does not guarantee the registry keeps the artifact forever. Retention/garbage collection can cause digest-based rollbacks to fail if the object has already been deleted.

Some registries offer an **immutable tag** feature to block overwriting release tags. That is a **registry policy**, not an inherent property of tags. Recording the digest remains valuable for auditing.

## 7. Multi-Platform: Same Index Digest, Different Image IDs

An image release may provide `linux/amd64` and `linux/arm64` under the same tag via an **OCI image index** pointing to per-platform manifests.

```mermaid
flowchart TD
  Index["team/api:1.4\nrepo@sha256:INDEX"] --> List["OCI index\nOne shared digest"]
  List --> AMD["Manifest AMD64\nDigest M_amd64"]
  List --> ARM["Manifest ARM64\nDigest M_arm64"]
  AMD --> CfgAMD["Config AMD64\nImage ID C_amd64"]
  ARM --> CfgARM["Config ARM64\nImage ID C_arm64"]
```

When two hosts pull the same **index digest**:

- The AMD64 host typically receives the AMD64 manifest, config, and layers.
- The ARM64 host typically receives the ARM64 manifest, config, and layers.
- Two hosts can reference **the exact same index digest** while having different Image IDs.

This is correct behavior for multi-platform images, not evidence that the two hosts deployed the wrong release.

```bash
# View the actual platform of the local image.
docker image inspect \
  --format '{{.Os}}/{{.Architecture}}' alpine:3.21

# View the index/manifest from the registry (requires Buildx and network).
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

An index may include descriptors for attestations/metadata alongside runnable manifests; inspect the media type and platform when reading the list.

| Reference | What Is Fixed | Meaning in Multi-Arch Execution |
| --- | --- | --- |
| `repo:1.4` | Only the tag name, which can move | Selects platform from whichever index the tag currently points to |
| `repo@sha256:INDEX` | Index content | Selects the platform manifest within the pinned index |
| `repo@sha256:M_amd64` | Specific AMD64 manifest | May not fit an ARM64 host |
| Image ID `sha256:C_amd64` | Local image config | Not by itself a repository reference for pulling |

The symbols `INDEX`, `M_amd64`, and `C_amd64` are symbolic names, not valid digests. For releases running on multiple architectures, pinning the **index digest** usually clearly identifies the set of published variants.

## 8. Hands-On: Distinguishing Image ID, Tag, and RepoDigests

This lab uses an accessible Docker Engine and only adds/removes local tag names dedicated to the lab. No registry push permissions are required. If the image is already cached locally, you can still inspect it without re-pulling.

### Step 1 — Pull and Observe Docker Image Columns

```bash
docker version
docker pull alpine:3.21
docker image ls --digests alpine
```

Note the `REPOSITORY`, `TAG`, `DIGEST`, and `IMAGE ID` columns. Record the **actual values** on your machine rather than using a digest copied from an article, because the registry can update tag contents.

### Step 2 — Compare ID and RepoDigests

```bash
docker image inspect \
  --format 'id={{.Id}}' alpine:3.21

docker image inspect \
  --format 'tags={{json .RepoTags}}' alpine:3.21

docker image inspect \
  --format 'digests={{json .RepoDigests}}' alpine:3.21

docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}}' alpine:3.21
```

Observation: `.Id` identifies the local image config; `.RepoDigests` can contain the digest of the manifest or image index. The two strings do not need to match.

### Step 3 — Add Two Tags Without Creating Another Image

```bash
docker image tag alpine:3.21 identity-lab:dev
docker image tag alpine:3.21 identity-lab:qa

docker image inspect --format '{{.Id}}' identity-lab:dev
docker image inspect --format '{{.Id}}' identity-lab:qa

docker image ls identity-lab
```

Both new tags point to the same Image ID. If the number of filesystem layers does not change, that is the expected result: assigning a new tag name does not create layers.

### Step 4 — View Filesystem Layer DiffIDs

```bash
docker image inspect \
  --format '{{json .RootFS.Layers}}' \
  identity-lab:dev

docker image history identity-lab:dev
```

`.RootFS.Layers` typically lists **DiffIDs of uncompressed layers**. `docker image history` describes command/metadata history and does not guarantee each row maps to exactly one filesystem layer. Do not confuse the two types of information.

### Step 5 — Remove Only the Lab Tags

```bash
docker image rm identity-lab:dev
docker image rm identity-lab:qa

docker image inspect --format '{{.Id}}' alpine:3.21
```

The original `alpine:3.21` image usually still exists. If Docker reports an object is in use, check references before deciding what else to do; avoid `image prune -a` or force-removing images used for work outside the lab.

### Step 6 — Observe the Index on the Registry

If Buildx and registry connectivity are available:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Compare the digest shown on the registry, the platform list, and the Image ID of your local image. If Buildx is not installed, note the environmental limitation; you can complete the first five steps without this step.

**Expected outcome:** You can explain why different tags share the same Image ID, why Image ID differs from registry digest, and why a single image index can correspond to multiple Image IDs across platforms.

## 9. Build, Tag, Push: Which Identifier Appears at Each Step?

A build and release pipeline typically flows through a sequence:

```mermaid
flowchart LR
  A["Source + Dockerfile"] --> B["BuildKit build"]
  B --> C["Test and scan"]
  C --> D["Version tag"]
  D --> E["Push to registry"]
  E --> F["Record manifest/index digest"]
  F --> G["Deploy repo@digest"]
  G --> H["Audit + rollout verification"]
```

At each stage:

- **Build**: Docker/BuildKit creates layers and image config. If the image is loaded into the local Docker Engine, Image ID can be used to identify it.
- **Tag**: assigns a readable name, e.g., `registry.example.com/team/api:1.4.2`. This is a local reference until pushed.
- **Push**: the registry receives the manifest or image index and required blobs; the artifact acquires a **published manifest/index digest**.
- **Deploy**: the target environment pulls via `repository@digest` to specify the exact object approved by the release.

A pitfall to avoid is taking a build job's **local Image ID** and assuming it is the **registry digest**. When Buildx builds multi-platform images, it can push an **image index** directly; not every platform is necessarily loaded into the local image store.

### 9.1. A Dockerfile Demonstrating the Difference Between Changing Config and Changing Tag

In a separate lab directory, create a Dockerfile:

```dockerfile
FROM alpine:3.21
LABEL org.example.lesson="identity"
CMD ["sh", "-c", "echo image ready"]
```

Build and inspect:

```bash
docker build -t identity-build-lab:1.0 .
docker image inspect --format '{{.Id}}' identity-build-lab:1.0

docker image tag identity-build-lab:1.0 identity-build-lab:stable
docker image inspect --format '{{.Id}}' identity-build-lab:stable
```

Both tags have the same Image ID. If you edit the `LABEL` value and **rebuild** onto the same tag, the config can change and the new Image ID changes as well. Using the same tag name does not guarantee the same build. With reproducible builds, reproducibility still depends on base image, inputs, toolchain, metadata/timestamps, settings, and the build process.

Clean up the lab names when finished:

```bash
docker image rm identity-build-lab:stable
docker image rm identity-build-lab:1.0
```

### 9.2. How Important Is the Registry Digest After Push?

Suppose the pipeline published `registry.example.com/team/api:1.4.2`. Record:

| Information | Example | Purpose |
| --- | --- | --- |
| Repository and tag | `team/api:1.4.2` | Human-readable version identification |
| Published manifest/index digest | Full `sha256:...` | Pin the exact artifact from the registry |
| Built platforms | `linux/amd64`, `linux/arm64` | Document supported variants |
| Source commit/build ID | Commit or CI build number | Trace back to source/toolchain |
| Test, scan, signature evidence | CI artifacts and attestations | Verify release policy compliance |

Some registries support **immutable tags** to forbid overwriting `1.4.2`. This is a registry policy, not an enforced rule of Docker tags; recording the digest on release is still good practice.

## 10. Choosing Tag vs. Digest When Deploying with Docker Compose

### 10.1. Development Environments

In development, readable tags are often convenient:

```yaml
services:
  api:
    image: registry.example.com/team/api:dev
    ports:
      - "127.0.0.1:8080:8080"
```

The `dev` tag can change after every push. Pulling the new image and recreating the container depend on deployment actions and pull policy. Simply running `docker compose restart` on existing containers will **not automatically replace the image**.

### 10.2. Environments Requiring Traceability

In approved deployments, you can use a **repository@digest** reference:

```yaml
services:
  api:
    # Replace placeholder with an actual confirmed digest from the registry.
    image: "registry.example.com/team/api@sha256:<64-hex-digest>"
    ports:
      - "127.0.0.1:8080:8080"
```

Examples containing `<64-hex-digest>` are not runnable verbatim. In practice, CI/CD typically injects the real digest into the deployment manifest/config or provides vetted environment variables; do not copy placeholder examples for deployment.

Once you have a valid configuration, validate:

```bash
docker compose config
docker compose up -d
docker compose ps
```

`docker compose config` only validates the configuration after interpolation; it does not prove the registry holds the artifact, the image is signed, the application can run, or the database is compatible.

In some valid references, tag and digest can appear together such as `repo:tag@sha256:digest`; when a digest is present, **content is pinned by the digest**. For operator readability, you can use `repo@digest` in deployments and record the version tag in separate release metadata.

### 10.3. Rollback Requires the Old Digest and an Existing Artifact

If the `prod` tag moved from build A to build B, calling `repo:prod` again **does not restore A**. You need build A's digest D1 saved from the previous release, while ensuring the registry still retains D1.

However, pinning a digest only solves getting **the right image artifact**. Rollback can still fail if database schemas underwent incompatible migrations, volume/data changed, secrets/configs are gone, or dependency protocols are incompatible. Therefore, test both application and data rollback.

### 10.4. Pinning Base Images in a Dockerfile

Beyond deployments, digests can also appear when selecting a base image:

```dockerfile
# Format example; replace placeholder digest with a real digest.
FROM alpine:3.21@sha256:<64-hex-digest>
```

This makes the **base artifact** used for the build explicit. When a release needs security patches, the pipeline must deliberately pick a new digest, build/test/scan, and publish a new artifact. An image index digest can serve multiple platforms; an individual manifest digest must match the target build platform.

## 11. Digest Pinning and Supply-Chain Security

Digests are the foundation for integrity and traceability: an overwritten tag cannot silently make the same digest string point to different content. However, **a content hash does not prove a trusted source, absence of vulnerabilities, or legitimacy of the image**. A malicious image still has a valid digest.

| Goal | What Digest Supports | What Must Be Added |
| --- | --- | --- |
| Deploy exact verified image bytes | Pin published manifest/index | Registry retention and artifact distribution capability |
| Detect tag mutation | Compare before/after digests | Release metadata, monitoring registry write permissions |
| Verify image provenance | Digest identifies the object to verify | Signatures, provenance/attestation, builder identity |
| Detect vulnerable dependencies | Scan the exact deployed artifact | SBOM, vulnerability scanner, update policy |
| Stable service operation | Redeploy exact image | Healthchecks, resources, networking, data, and backups |
| Rollback | Record old release digest | Artifact retention and migration/compatibility checks |

Digest pinning can also leave an old image running too long if no update process exists. Therefore, establish cycles to review CVEs, update bases/dependencies, rebuild with Dockerfile/BuildKit, test, publish a **new** digest, and deploy in a controlled manner.

In multi-platform systems, signing/attestation and verification policies also require understanding **which object is being signed**: the release index, individual manifests, or other artifacts. Do not merely compare SHA-256 strings mechanically.

## 12. Common Misconceptions and Errors

| Symptom / Misconception | Cause | How to Verify |
| --- | --- | --- |
| Two different tags must be two different images | Multiple tags point to the same local image config | Compare `.Id` of both references |
| Image ID does not match digest from pull | Config digest differs from manifest/index digest | Compare `.Id`, `.RepoDigests`, and OCI structure |
| DIGEST column shows `<none>` | Locally built image has no recorded RepoDigest yet | Check `.RepoDigests`; image still has an Image ID |
| Same tag but two hosts run different code | Tag changed; hosts pulled at different times or stale cache | Read digest, platform, and pull timestamp |
| Same index digest but different Image IDs | Hosts selected different AMD64/ARM64 configs | Check `.Os`/`.Architecture` and image index |
| `latest` lacks the newest patch | `latest` is a regular tag, not guaranteed newest | Check release contents, digest, and metadata |
| After `docker restart` app still runs old version | Restart does not recreate container from new image | Pull/build and recreate the container |
| `manifest unknown` when pulling by digest | Wrong repository/digest, missing blob, registry permissions, or unsupported manifest type | Check repo, digest, credentials, retention, registry |
| `no matching manifest for linux/...` | Index lacks variant for that platform | Inspect index; choose matching image/platform |
| Valid digest yet image has vulnerabilities | Hash does not certify quality or origin | SBOM, scanning, signature/provenance, and policies |
| Digest-based rollback fails | Artifact deleted or external systems incompatible | Retention, backup/mirror, migrations, and config |

Quick workflow for inspecting local image metadata:

```bash
docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  alpine:3.21

docker image inspect \
  --format 'tags={{json .RepoTags}} digests={{json .RepoDigests}}' \
  alpine:3.21

docker image inspect \
  --format '{{json .RootFS.Layers}}' alpine:3.21

docker image ls --digests alpine
```

Read in order: **local ID → tag/digest names → platform → DiffIDs**. To determine the exact object on the registry, further inspect the manifest/index via the registry or Buildx.

## 13. Scenarios and Self-Check Exercises

### Scenario A: Staging and Production Share the `prod` Tag

Both environments specify `team/api:prod`. Staging pulled the tag after a new push, while production still runs containers created earlier.

Explain why identical tag configuration does not prove both environments run the same artifact. Recommend using an approved `repository@digest` and recording platform, CI details, and post-rollout readiness checks.

### Scenario B: Multi-Platform Index

A pipeline publishes an OCI index for `linux/amd64` and `linux/arm64`. Two hosts pull the same `repo@sha256:INDEX`, yet `docker image inspect .Id` differs.

Describe the sequence of hashed objects: **index → platform manifest → image config → layer blobs**. Explain why having the same index digest and different Image IDs is completely consistent.

### Scenario C: Retagging Without Rebuilding

You pulled `alpine:3.21` and ran `docker image tag alpine:3.21 identity-lab:qa`. The Image ID did not change.

Point out what changed in the **name reference**, what stayed the same in **config/layers**, and why you cannot conclude the image has been published to a registry.

### Self-Check Questions

1. Which object is an Image ID the digest of?
2. Is the `latest` tag guaranteed to contain the newest application version?
3. Why can two different tags have the same Image ID?
4. Why does Image ID usually differ from `repository@sha256:digest`?
5. `RootFS.Layers` stores DiffIDs and the manifest stores layer blob digests: do these two hash identical content?
6. When can `.RepoDigests` be empty even though the image is usable?
7. Why can one OCI image index digest correspond to multiple Image IDs?
8. Does `docker restart` make a running container pick up a new image from a tag?
9. What benefits does digest pinning bring to auditing and rollback, and what limitations remain?
10. Why is a digest insufficient to prove an image was built by a trusted pipeline?
11. When releasing multi-platform images, what metadata should be recorded besides the version tag?
12. Why must operators verify registry retention before promising digest-based rollback?

**Hands-on assignment:** Complete the six steps in Section 8, then build a table of **Reference Name — Identified Object — Mutable or Not** covering Image ID, tag, manifest digest, index digest, and layer DiffID. Using actual output, explain two scenarios: "same tag but different Image IDs" and "same index digest but different Image IDs."

**Key takeaway:** **Tag** answers "where does this name currently point?", **Image ID** answers "what is the local image config content?", and **repository@digest** answers "which specific manifest or index is referenced on the registry?" When releases require traceability, use tags for readability, but record and deploy verified digests along with platform, provenance, and appropriate security policies.
