# Inspecting Manifests, Image Layers, and Storage Usage

> **Chapter:** Container. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — operating Sonatype Nexus Repository to manage, distribute, and control artifacts in build/release pipelines, including hosted/proxy/group repositories, Maven, npm, Docker registry, CI/CD, storage, permissions, and troubleshooting.

## 1. Problem Statement: Why Does Image Size Not Match the Numbers You See?

An operations team managing Nexus Repository has hundreds of Docker tags. The dashboard reports rapid component growth and the blob store filesystem is nearly full, while `docker image ls` on a developer's machine shows a lower total size. The team needs to answer:

- Does a Docker tag represent a component or a layer?
- What information do a manifest and manifest list contain? Does the tag's digest match the manifest digest for each architecture?
- Can multiple images share layers? If so, how do you calculate size without double-counting?
- How do you inspect assets in Nexus and correlate them with running images?
- Do cleanup policies delete tags, manifests, or layers? What happens to images pulled only by digest?

**Core point:** you must separate **components/tags**, **manifests**, **layer blobs**, and **physical storage usage**. Each object has a different role and counting method. Counting tags does not show storage size; summing layer sizes across every manifest can double-count; looking at `docker image ls` is not the blob store usage metric on Nexus.

After this lesson, learners will be able to:

1. Read Docker/OCI manifests, image indexes/manifest lists, configs, and layer digests.
2. Query tags, manifests, digests, and platforms using Docker CLI/Registry API.
3. Inspect components/assets of a Docker repository in Nexus and identify shared layers.
4. Estimate logical size and measure physical blob store usage accurately.
5. Design cleanup/retention without accidentally deleting manifests or layers in use.
6. Build capacity reports by repository, image, tag, digest, and timestamp.

Examples use Nexus host `nexus.example.internal`, Docker repository `docker-hosted`, and image `team-payment/payment-api:1.8.0`. Actual endpoints/paths/ports depend on Nexus connector and path-based routing settings.

## 2. Component Model: Tag → Manifest → Config and Layers

Docker images distributed through a registry are not a single file. The registry stores manifests and the blobs referenced by manifests. A schema 2/OCI image manifest typically describes:

- **Config descriptor:** points to the JSON config containing architecture, OS, entrypoint, environment, history, and runtime config.
- **Layer descriptors:** list of digests, media types, and sizes of each layer.
- **Manifest digest:** digest of the manifest content; changing manifest content produces a different digest.
- **Tag:** mutable alias pointing to a manifest.

```mermaid
flowchart TD
    T["Tag: 1.8.0"] --> M["Image manifest"]
    M --> C["Config blob"]
    M --> L1["Layer: base OS"]
    M --> L2["Layer: runtime"]
    M --> L3["Layer: application"]
    T2["Tag: 1.8.1"] --> M2["Manifest 1.8.1"]
    M2 --> C2["Config blob"]
    M2 --> L1
    M2 --> L2
    M2 --> L4["Layer: app update"]
```

In the example, both manifests reference the base OS and runtime layers. The registry can store each unique layer blob once in the repository even when multiple manifests use it. Layers account for most of the storage size; tags and manifests are much smaller.

### 2.1. How Nexus Defines Components and Assets

Under the Nexus model:

- A **Docker component** is defined by a **tagged manifest**. Tags and layers are not counted as independent components.
- A **Tag** is an asset/alias pointing to a manifest; the tag name participates in component identity.
- A **Manifest** is a metadata asset listing config/layer descriptors.
- A **Layer** is a binary blob that multiple manifests can reference; a shared layer is stored once in the repository.
- A **Config** is a blob containing image configuration metadata; do not overlook it when inspecting assets.

| Case | Nexus Component Count |
| --- | ---: |
| Push 3 tags, each pointing to a distinct manifest | 3 |
| Push 3 tags all pointing to one manifest | 1 |
| 3 manifests sharing 8 layers with 2 unique layers | Component count is determined by manifests/tags; layers do not add to component count |

This explains why component count is not proportional to blob size. One image may contain many large layers yet count as a single component. Conversely, many distinct tags can create many components even when most layers already exist. <https://help.sonatype.com/en/nexus-repository-component-definitions.html>

## 3. Single Manifest vs. Multi-Architecture Manifest List

### 3.1. Single Image Manifest

A manifest for one platform typically contains schema/media type, a config descriptor, and a list of layer descriptors. Below is an abbreviated OCI-style example:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:1111111111111111111111111111111111111111111111111111111111111111",
    "size": 7024
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:2222222222222222222222222222222222222222222222222222222222222222",
      "size": 28100432
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:3333333333333333333333333333333333333333333333333333333333333333",
      "size": 8419234
    }
  ]
}
```

The digests here are examples, not real digests. The `size` field in a descriptor is the blob size described by the registry for that media representation; when summing, distinguish compressed layer bytes from uncompressed size or what runtimes display.

### 3.2. Manifest List / OCI Image Index

A multi-platform tag can point to an **image index** (OCI) or **manifest list** (Docker). The index contains descriptors of child manifests by platform, such as `linux/amd64` and `linux/arm64`. Each platform manifest references its own config and layers; some layers may be shared if their content is identical.

```mermaid
flowchart TD
    TAG["Tag: payment-api:1.8.0"] --> IDX["OCI index / Docker manifest list"]
    IDX --> AMD["Manifest linux/amd64"]
    IDX --> ARM["Manifest linux/arm64"]
    AMD --> AC["amd64 config"]
    AMD --> AL["amd64 layers"]
    ARM --> RC["arm64 config"]
    ARM --> RL["arm64 layers"]
```

The index digest represents the **entire index**, whereas each child manifest's digest identifies the corresponding platform. Consequently:

- `docker pull image:tag` selects the manifest matching the client's platform.
- A successful pull on an amd64 node does not prove an arm64 node can pull when upstream connectivity drops.
- Multi-architecture image capacity reports must include all required manifests/platforms and deduplicate layers by digest.
- Release records should capture the index digest along with key platform digests when deploying across platforms.

Docker clearly describes manifest lists/indexes as top-level objects referencing platform-specific manifest digests. <https://docs.docker.com/dhi/explore/security-concepts/digests>

## 4. Tags, Digests, and Immutable Content

Tags like `latest`, `1.8`, and `1.8.0` are human-readable names; depending on registry policy, a tag can move to another manifest when re-pushed. A `sha256` digest is computed over the manifest or index bytes; the digest changes whenever the corresponding content changes.

| Reference | Example | Meaning |
| --- | --- | --- |
| Tag | payment-api:1.8.0 | Alias resolved by registry to a manifest |
| Manifest digest | payment-api@sha256:abc... | Identifies a specific manifest |
| Index digest | payment-api@sha256:def... | Identifies a multi-platform manifest list |
| Platform manifest digest | payment-api@sha256:789... | Identifies a specific image for one platform |
| Layer digest | sha256:222... | Identifies a layer blob |

In production, keep both the **release tag** and the **approved digest**. Tags help operators identify versions; digests ensure deployment systems fetch exact content. Do not assume a tag is immutable just because it follows semantic versioning; policies and publish permissions are required to prevent redeploy overwrites.

## 5. Inspecting Manifests and Digests with Docker CLI

The following commands require matching Docker CLI/Buildx, working registry routing, and an account with read permissions. Example using path-based routing:

```bash
docker login nexus.example.internal

docker buildx imagetools inspect \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0
```

`imagetools inspect` displays the media type, digest, and per-platform manifests for multi-platform images. To pull only one platform:

```bash
docker pull --platform=linux/amd64 \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

docker image inspect \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0 \
  --format '{{json .RepoDigests}}'
```

Repeat with `--platform=linux/arm64` if the organization deploys that architecture and the image has a matching manifest. If Nexus uses a connector port or subdomain instead of path-based routing, adjust the image reference to the actual URL; do not insert Maven-style `/repository/docker-hosted/` paths into Docker references without verifying routing.

### 5.1. Inspecting via Registry HTTP API V2

The Registry API provides a manifest endpoint:

`GET /v2/<name>/manifests/<reference>`

Here, `reference` can be a tag or a digest. The `Accept` header affects which manifest media type the registry returns. To inspect an image index/manifest list, request the corresponding media types:

```bash
curl --fail --silent --show-error \
  -H 'Accept: application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json' \
  https://nexus.example.internal/v2/docker-hosted/team-payment/payment-api/manifests/1.8.0
```

This command illustrates anonymous-read environments or ones with an appropriate authentication header configured. For registries requiring tokens, execute the Docker Registry authentication challenge/token flow; never hardcode bearer tokens in shell history. Using `curl` directly against a path-based API also depends on Nexus's Docker connector/host mapping configuration. <https://docs.docker.com/reference/api/registry/latest/operations/GetImageManifest/>

The `Docker-Content-Digest` header helps cross-check the returned manifest digest. To save a manifest for analysis:

```bash
curl --fail --silent --show-error \
  -H 'Accept: application/vnd.oci.image.manifest.v1+json, application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.v2+json, application/vnd.docker.distribution.manifest.list.v2+json' \
  -D manifest.headers \
  -o manifest.json \
  https://nexus.example.internal/v2/docker-hosted/team-payment/payment-api/manifests/1.8.0

grep -i 'Docker-Content-Digest' manifest.headers
```

Do not edit `manifest.json` and treat the old digest as still valid; the digest is bound to the exact byte representation. If media type or serialization changes, the corresponding digest may also differ.

## 6. Inspecting Components and Assets in Nexus

In the Nexus UI:

1. Go to **Search → Docker** (labels/menus may vary across UI versions).
2. Select the Docker repository to inspect, e.g., `docker-hosted`.
3. Locate the image name and corresponding component/tag.
4. Open the component to view the asset list: manifest, config/layers, or related metadata assets.
5. Select each asset to inspect its summary, file size, checksum, and path displayed by Nexus.
6. Cross-check the tag name, manifest digest, and layer descriptors with outputs from Docker CLI/Registry API.

**Component count does not count layers.** If the UI shows three components for three tags, that does not mean Nexus stores three separate copies of every layer. A layer with the same digest can be referenced by many manifests while being stored only once in the repository. <https://help.sonatype.com/en/repository-manager-concepts.html>

### 6.1. Distinguishing Browse/Search from Registry Data

Search/Browse is useful for viewing components, but in large systems:

- Search indexes/Browse nodes can lag behind uploads or cleanups; do not use an empty search result as sole proof that a manifest does not exist.
- Check the hosted repository directly and test `docker pull` using a consumer account.
- On errors, record the response status, request ID, timestamp, and relevant Nexus logs.
- Never read/modify/delete blob files directly on the filesystem to verify layers; Nexus manages metadata and blob references.

## 7. Calculating Storage: Logical Size vs. Physical Size

### 7.1. Summing Sizes in a Manifest Estimates Logical Bytes

For a single manifest, you can sum the config and layer sizes to estimate the referenced image content:

```text
logical_size(image) ≈ config.size + sum(layer.size)
```

This is a **sum of descriptor sizes**. It is useful for estimating one image's payload, but does not accurately reflect how much blob store space increases when pushing an image to Nexus.

### 7.2. Physical Size Must Exclude Shared Layers

Suppose:

| Image | Layer Digest | Descriptor Size | Notes |
| --- | --- | ---: | --- |
| payment-api:1.8.0 | sha256:baseA | 120 MiB | Base layer |
| payment-api:1.8.0 | sha256:runtimeB | 35 MiB | Runtime |
| payment-api:1.8.0 | sha256:appC | 28 MiB | Application |
| order-api:2.3.0 | sha256:baseA | 120 MiB | Shared |
| order-api:2.3.0 | sha256:runtimeB | 35 MiB | Shared |
| order-api:2.3.0 | sha256:appD | 22 MiB | Different application |

The sum of layer sizes per manifest is 360 MiB. However, the total **unique layer payload** is only:

`120 + 35 + 28 + 22 = 205 MiB`

The 155 MiB difference is the double-counted portion. These numbers illustrate deduplication math only, not a Nexus benchmark.

Across multiple manifests, estimate more accurately as follows:

1. Collect descriptor digests and sizes from all manifests/indexes in scope.
2. Deduplicate by **blob digest** (configs and layers should be tracked appropriately by type).
3. Add each unique blob digest's size only once.
4. Reconcile against blob store usage, noting metadata, temporary uploads, soft-deleted blobs, compression/backend overhead, and other formats sharing the store.

### 7.3. Separating Measurements

| Measurement | How to Obtain | Question Answered |
| --- | --- | --- |
| Component count | Nexus Search/Browse or appropriate API | How many tagged manifests/components exist? |
| Asset count | Open component or list assets | Which manifest/config/layer assets are referenced? |
| Descriptor size | Manifest JSON | How large are the blobs declared by the image? |
| Unique digest sum | Aggregate unique blob digests | What is the manifest payload after deduplication? |
| Repository/store usage | Nexus blob store UI/metrics or backend usage | How much physical storage is consumed? |
| Filesystem usage | `df`, infra tools, or storage metrics | How much volume/backend space remains free? |
| Docker local image size | `docker image ls`, `docker image inspect` | How does the local runtime display size? |

These figures **cannot substitute for one another**. `docker image ls` reflects the local engine, expanded/virtual layer accounting, and node cache; the Nexus blob store reflects server-side storage with deduplication and repository metadata. Differences between the two are normal. <https://help.sonatype.com/en/repository-manager-concepts.html>

## 8. Why Summing Multiple Manifests Often Skew Reports

Nexus stores a layer once per repository even when many manifests reference it. If you sum every layer across every manifest, shared layers are counted repeatedly. Additionally:

- An image index can contain manifests for multiple platforms; summing the index and all child manifests carelessly can double-count.
- A manifest includes `config.size` and `layers[].size`; do not omit configs when reporting full payloads.
- A single digest can be referenced by multiple tags/manifests.
- Identical layer content with different media types/representations can have different digests; rely on actual digests, not layer names.
- Incomplete upload temporary blobs and soft-deleted blobs can impact physical usage even though they do not appear as active components.
- A blob store may hold multiple repositories/formats if shared; usage does not belong to just one image.

### 8.1. Aggregating Unique Layer Bytes with jq

Once manifest JSON files for lab images are collected, extract layer descriptors and sum unique bytes by digest:

```bash
jq -r '
  .layers[]? |
  [.digest, (.size | tostring)] |
  @tsv
' manifest.json
```

For multiple manifests saved as JSON files in `manifests/`:

```bash
find manifests -name '*.json' -print0 |
  xargs -0 -r jq -r '
    .layers[]? |
    [.digest, (.size | tostring)] |
    @tsv
  ' |
  sort -k1,1 |
  awk -F '\t' '!seen[$1]++ { total += $2 } END { printf "unique_layer_bytes=%0.f\n", total }'
```

This aggregates **logical layer bytes** from the prepared manifests. It does not include config blobs, does not automatically fetch child manifests of an index, and does not measure the blob store directly. For OCI indexes/manifest lists, first extract `manifests[].digest`, call the registry to fetch each manifest by digest, save those JSONs, and then run unique-layer aggregation. Do not parse layer lists on an index directly because indexes do not hold layer descriptors.

If the same digest appears with two different sizes, stop and investigate; the digest of identical bytes must be consistent. Never silently pick one value.

## 9. Monitoring Blob Store Capacity and Growth Trends

### 9.1. Measuring from Nexus and Infrastructure

Open **Settings → Blob Stores** to check usage/quotas/status of the blob store used by `docker-hosted`. If the store is shared, the metric reflects shared usage, not Docker alone. In the repository/component view, inspect asset sizes when analyzing an image.

Nexus provides a Metrics API and system info for monitoring integration; API paths/metric names depend on version. Check the instance's REST API/metrics before writing exporters instead of hardcoding metrics absent in the running version. At the same time, monitor filesystem or object storage at the infrastructure layer.

Read-only Linux example:

```bash
df -h /srv/nexus-data
df -i /srv/nexus-data
findmnt -T /srv/nexus-data
```

Do not run `du -sh` on internal blob directories to attribute storage per Docker image unless Nexus provides a supported mapping. Blob filenames are not human-readable manifest/layer names; accessing or deleting them can break metadata/blob relationships.

### 9.2. Growth Reporting

| Metric | Operational Meaning | How to Analyze |
| --- | --- | --- |
| Blob store usage (bytes) | Total physical usage | Daily/weekly delta and days-to-full forecast |
| Filesystem free bytes / inodes | File backend headroom | Alert before exhaustion thresholds |
| Docker component count | Number of tagged manifests | Break down by repository/image/tag |
| Unique manifest count | Distinct manifest digests | Spot tags pointing to identical content |
| Unique layer digest count | Distinct layer blobs | Identify reused layers |
| Asset size distribution | Layer/config sizes | Detect abnormally large images/layers |
| Upload temporary files | Incomplete uploads | Track failed pushes, runner timeouts |
| Soft-deleted data | Inactive blobs awaiting reclamation | Correlate with cleanup/compact |

Maintain an inventory mapping owner/team, repository, image name, tag, index digest, and release date. Without owners, cleanup policies can easily delete images still needed for rollback.

### 9.3. Capacity Forecasting

Do not multiply component count × average image size to forecast storage because layers are shared. A better model is:

`Projected usage = current physical usage + expected new unique blobs - reclaimed blobs + growth buffer`

Estimate new unique blobs based on digests not yet present in the repository; budget for metadata, multi-platform images, temporary uploads, version retention windows, and blob reclamation rates. Blob stores shared across multiple formats must account for total combined load.

**Hypothetical example:** the blob store is currently 1.2 TiB, adding an average of 45 GiB/week of unique layers/configs, with cleanup reclaiming an average of 15 GiB/week. Net growth is roughly 30 GiB/week, nearly 120 GiB in four weeks. These numbers illustrate planning math only; use actual trend metrics and release schedules.

## 10. Cleanup: Tags, Manifests, and Layers Have Linked Lifecycles

Docker cleanup must be configured respecting reference relationships:

1. **Docker - Delete incomplete uploads:** soft-deletes unfinished temporary uploads in temporary storage past a configured age. Targets restarted/interrupted uploads.
2. **Admin - Cleanup repositories using their associated policies:** applies cleanup policies to soft-delete old components/tags matching criteria.
3. **Docker - Delete unused manifests and images:** soft-deletes manifests/layers no longer referenced by any tag/manifest; cleans up orphaned blobs after component cleanup.
4. **Admin - Compact blob store:** for file blob stores, the compact task reclaims hard-deleted storage after soft-deletes per Nexus mechanics.

These steps do not imply every backend behaves identically; consult the tasks/cleanup behavior for the specific blob store in use. <https://help.sonatype.com/en/cleanup-policies.html>

### 10.1. Warning: Digest-Only Images

Sonatype warns that the **Docker - Delete unused manifests and images** task can delete manifests/layers referenced solely by digest if no tag references them. Example:

```bash
docker pull nexus.example.internal/docker-hosted/team-payment/payment-api@sha256:0123456789abcdef
```

A digest reference does not create a tag reference. If no tag points to that manifest, the GC task may treat the manifest/layers as unreferenced and remove them. In a hosted repository, this data loss may be unrecoverable from upstream. <https://help.sonatype.com/en/tasks.html>

**Prevention:**

- Keep durable tags on images/digests still needed for deployment or rollback.
- Maintain an inventory of running digests and digests within the rollback window.
- Run Docker GC only after reviewing tag/manifest references and receiving retention approval.
- Test digest-based pulls after cleanup in a lab.
- Do not rely on a node's local cache to assume the registry still holds an image.

### 10.2. Age in Hours When Cleaning Incomplete Uploads

The **Docker - Delete incomplete uploads** task has an **Age in Hours** parameter specifying the minimum age of incomplete upload files before soft-deletion. Setting the threshold too low can disrupt long-running active uploads; setting it too high lets temporary files consume space longer. Base it on image size, bandwidth, timeouts, and maximum push duration.

Do not use the incomplete uploads task to clean published layers/manifests; the two datasets have distinct lifecycles. <https://help.sonatype.com/en/tasks.html>

## 11. Verifying Images After Cleanup and Ensuring Rollback Capability

A post-cleanup verification procedure should include:

1. Pick a tag running in production and a release digest needed for rollback.
2. Verify the tag/digest on Nexus hosted using Docker CLI or the Registry API.
3. Pull from a fresh Docker daemon without relying on pre-existing local images.
4. For multi-platform images, pull or inspect every supported platform.
5. Compare manifest/index digests against release records.
6. Cross-check cleanup task logs and the retained tag/digest inventory.

Example:

```bash
docker buildx imagetools inspect \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

docker pull \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0
```

If the organization deploys digest-only, ensure referenced digests are also referenced by retention-protected tags or another tested, designed retention mechanism. Blob store/database backups do not replace daily cleanup control; good cleanup policies do not replace backup/restore either.

## 12. Common Troubleshooting

| Symptom | Possible Cause | Investigation |
| --- | --- | --- |
| Low Nexus component count but large blob store | One component has many large layers; layers do not count as components | Inspect asset sizes and blob store usage |
| Sum of manifest layer sizes exceeds store usage | Multiple manifests share layers; manifest sum double-counts | Aggregate unique digests, compare to physical usage |
| `docker image ls` larger/smaller than Nexus usage | Difference between local expanded/shared layers and server compressed/unique blobs | Compare same image/digest, not local totals vs. repository |
| Tag exists but image pull fails | Missing manifest/layer, wrong routing/auth/connector, or storage inconsistency | `GET` manifest, check digest, pull on fresh daemon, read logs |
| amd64 pulls, arm64 fails | Index missing platform or platform-specific manifest/layer absent | `imagetools inspect`, read child manifests |
| Docker tag points to different digest than release record | Tag updated/redeployed or another pipeline pushed collision | Halt deploy, verify owner/build, pin digest |
| Disk stays full after cleanup policy | Cleanup soft-deleted only; not compacted yet or blobs still referenced | Inspect cleanup tasks, unused blobs, and compact |
| Docker GC removed rollback image | Image referenced only by digest, no tag | Check backup, add tags/retention, fix policy |
| Incomplete uploads growing | Runner/network timeouts, registry routing, or interrupted pushes | Inspect push logs, Age in Hours, and backend |
| Identical layers still consume extra space | Digests differ due to bytes/encoding, or layers reside in separate repos | Compare digests/media types and repository boundaries |
| API returns unexpected manifest media type | Different `Accept` header or client negotiation | Send `Accept` matching OCI/Docker schema |
| Search does not show new component immediately | Browse/search index lag or wrong filter | Inspect repository directly and test pull/`GET` |

### Quick Investigation Workflow

1. Obtain the full image reference: registry host, repository name, tag/digest, platform.
2. Confirm the Docker routing/TLS/auth endpoint.
3. Read the manifest and digest; determine single vs. multi-platform.
4. Correlate descriptor/config/layer assets in Nexus.
5. Check logical descriptor bytes and unique digest bytes.
6. Measure physical blob store/backend usage.
7. Check cleanup/incomplete upload/compact tasks and run times.
8. Verify pull from a clean daemon and record the resulting digest.

Never modify the blob store filesystem directly, never delete layers by name, and never disable Docker GC/cleanup globally without evaluating capacity and retention.

## 13. Practical Exercise: Inventorying Manifests, Layers, and Storage

**Lab context:** Nexus Repository 3 with Docker hosted `docker-hosted`, blob store with metrics/usage, Docker client/Buildx, and two demo images:

- `team-demo/api:1.0.0` and `team-demo/api:1.0.1` sharing base layers.
- A multi-platform image containing `linux/amd64` and `linux/arm64`.
- Separate read consumer and write publisher accounts.

### Execution

1. **Record inventory:** save repository, image name, tag, owner, publish date, digest, and release record.
2. **Inspect:** use `docker buildx imagetools inspect` to get the index digest and platform manifests.
3. **Pull:** pull each platform onto the lab daemon; use `docker image inspect` to record `RepoDigests`.
4. **Fetch manifest:** call Registry API `GET` with appropriate `Accept` media types and save headers/body to a lab folder.
5. **Read descriptors:** record config digest/size, each layer digest/size, and platform.
6. **Compute unique bytes:** aggregate by digest across the manifest set; compare against total descriptor bytes to highlight shared savings.
7. **Inspect Nexus:** Search → Docker, open each component, list assets, sizes, and checksums.
8. **Measure store:** record usage/quota from Blob Stores and backend free space; record measurement timestamp.
9. **Simulate cleanup:** in an isolated lab, create an aged incomplete upload and observe `Docker - Delete incomplete uploads`; never run on production.
10. **Check digest-only:** publish/pull an image by digest and evaluate the impact of `Docker - Delete unused manifests and images`; do not execute GC on images that must be kept.
11. **Write report:** component count, manifest count, unique layer count, descriptor bytes, physical usage, shared layer savings, and retained release digests.

### Acceptance Form

| Code | Pass Condition | Evidence |
| --- | --- | --- |
| CTR-01 | Distinguish component/tag/manifest/config/layer | Accurate diagram and explanation |
| CTR-02 | Identify tag and platform manifest digests | Buildx/Registry API output |
| CTR-03 | List assets per component in Nexus | UI/API and sizes/checksums |
| CTR-04 | Calculate unique layer bytes without double-counting | Digest → size table and sum |
| CTR-05 | Distinguish descriptor size from physical usage | Timestamped Blob Store/backend metrics |
| CTR-06 | Identify multi-platform image | Index and two platform manifests |
| CTR-07 | Understand tag/manifest/layer cleanup impacts | Runbook, task configs, and lab checks |
| CTR-08 | Protect digest-only images needed for rollback | Inventory/tag references and retention decision |
| CTR-09 | Consumers can pull images after lab cleanup | Pull from fresh daemon, digest matches |

**Self-check questions:** Why does Nexus count one Docker component per tagged manifest rather than per layer? Why can three tags pointing to one manifest count as one component? Why is the sum of layer sizes across all manifests larger than actual storage? How does an image index digest differ from a `linux/amd64` manifest digest? Why cannot `docker image ls` be used directly to report Nexus storage usage? Which task cleans incomplete uploads and which deletes unused manifests/images? Why can an image referenced only by digest be removed by cleanup? Which fields must be saved to prove a running image matches the approved image?

Learners pass when they produce a Docker inventory with manifest/platform digests, calculate unique layer payloads, accurately reconcile blob store usage, and protect rollback images before cleanup.

## 14. Official References

- [Sonatype — How Components are Defined within Nexus Repository](https://help.sonatype.com/en/nexus-repository-component-definitions.html): a Docker component is a tagged manifest; tags/layers do not count as components; layers are shared and stored once.
- [Sonatype — Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): tags, manifests, layers, asset sizes, shared layers, and Docker image space consumption.
- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): Docker cleanup, soft delete, unused blobs, and compact.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): incomplete uploads, cleaning tags/manifests/images, and digest-only image warnings.
- [Docker — Get image manifest](https://docs.docker.com/reference/api/registry/latest/operations/GetImageManifest/): Registry API, tag/digest references, `Accept` media types.
- [Docker — Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests): manifest lists/indexes, platform manifests, and digests.
- [Sonatype — Nexus Repository 3.91.0–3.91.3 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-91-0-release-notes.html): Docker GC improvements, manifest/tag integrity, and format support.
