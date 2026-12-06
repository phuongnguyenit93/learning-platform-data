# LABEL to Store Metadata for Identification and Traceability

Once an image is built, pushed to a registry, and deployed across environments, a tag such as `api:1.0` rarely suffices to answer: **which application does this image belong to, which team maintains it, which release does it represent, and which source code revision produced it?** The **`LABEL` instruction in a Dockerfile** attaches key–value pairs to image metadata so this information can be inspected via the Docker CLI or management tooling.

This lesson belongs to the **Dockerfile** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Label governance connects Docker Engine, images/layers, Dockerfiles, BuildKit, Compose, and registries to **version traceability, build optimization, controlled deployments, and supply chain security**. However, `LABEL` is purely **descriptive** metadata—not a mechanism for source authentication, access control, secret protection, or container resource limits.

## 1. Role of `LABEL` in a Dockerfile

Modern, readable instruction syntax:

```dockerfile
LABEL key=value
```

A single instruction can set multiple labels:

```dockerfile
LABEL org.opencontainers.image.title="orders-api" \
      org.opencontainers.image.version="1.4.2" \
      com.example.team="platform"
```

When an image is built, these key–value pairs appear in the **image configuration** (typically read via `Config.Labels`). They travel with the image across mechanisms that preserve metadata. Downstream systems can read labels to display application names, owning teams, versions, and source links.

Example query:

```bash
docker image inspect --format \
  '{{json .Config.Labels}}' \
  orders-api:1.4.2
```

This succeeds only if `orders-api:1.4.2` exists in the Docker Engine the CLI is connected to; the name here is illustrative.

### What `LABEL` solves and does not solve

| Need | How `LABEL` helps | Limitations |
| --- | --- | --- |
| Application identification | Attaches name, description, component, team | Self-declared names do not prove a trusted source |
| Version traceability | Attaches version, commit revision, repository link | Does not prove that revision actually built the binary inside |
| Search and filtering | Docker CLI can filter images/containers by label | Filters only objects on the queried Engine |
| Observability support | Tooling can correlate logs, images, and deployments via metadata | Does not generate logs, metrics, or traces on its own |
| Governance standardization | Standardizes artifact descriptions across pipelines | Does not alter runtime config, networking, or resource limits |
| Supply chain security | Provides hints to cross-check against digests, SBOMs, and provenance | Does not replace signatures, attestations, and origin verification |

**Key takeaway:** `LABEL` stores **descriptive metadata**; it creates no application data files, exposes no ports, starts no programs, and grants no permissions to the application.

## 2. Where does `LABEL` live inside a Docker image?

A standard Docker image consists of **filesystem layers**, an **image config** object, and a manifest referencing that config and layers. `LABEL` writes data inside the **config**, unlike `COPY` which creates files inside the root filesystem.

```mermaid
flowchart TB
    DF["Dockerfile"] --> LABEL["LABEL title, version, revision, team"]
    DF --> FS["COPY / RUN: filesystem changes"]
    LABEL --> CONFIG["Image config JSON: Config.Labels"]
    FS --> LAYERS["Filesystem layers"]
    CONFIG --> MANIFEST["Image manifest"]
    LAYERS --> MANIFEST
    MANIFEST --> REGISTRY["Image in Docker image store / registry"]
    REGISTRY --> CONTAINER["Create container from image"]
```

In most cases:

- **`COPY`** adds or replaces file contents in a filesystem layer.
- **`RUN`** executes commands at build time and can create filesystem diffs.
- **`LABEL`** updates only image metadata; it requires no new filesystem layer containing file content.
- Changing `LABEL` can still change the **image config digest (usually the image ID)** because the resulting config JSON differs.
- If a new manifest references the new config, the **manifest digest** also changes even when filesystem layers remain identical.

Consequently, **images with identical file contents do not necessarily share the same image ID**. Never infer that two images with identical layer contents carry the same labels and metadata.

### Relationship to image history and caching

`docker image history` displays build steps including metadata instructions like `LABEL`, though **one history line does not always equal one filesystem layer**.

```bash
docker image history --no-trunc orders-api:1.4.2
```

This command can display build values and command strings. Review output before sharing it externally.

Changing only a version label still produces a new image ID. When release metadata changes frequently and you want to avoid invalidating expensive build steps, placing volatile release `LABEL`s **near the end of the Dockerfile** is helpful. Still, BuildKit determines caching from actual instructions and inputs; label placement alone is not the sole factor governing cache hits.

## 3. Syntax rules: keys, values, and writing labels

### 3.1. Single or multiple labels

```dockerfile
LABEL com.example.service="orders-api"
LABEL com.example.team="platform"
```

Or combine related labels:

```dockerfile
LABEL com.example.service="orders-api" \
      com.example.team="platform" \
      com.example.environment="test"
```

Each label has a **key** and a **string value**. Use `key=value` for clarity; the legacy `LABEL key value` syntax behaves differently with multiple words and should be avoided in new Dockerfiles.

### 3.2. Spaces and special characters

Values with spaces must be quoted/escaped per Dockerfile syntax:

```dockerfile
LABEL org.opencontainers.image.title="Orders API" \
      org.opencontainers.image.description="Order processing API"
```

Never write unquoted multi-word values expecting the parser to treat them as one string. For quotes or special characters, verify escaping rules of your active Dockerfile frontend.

**Note:** labels are not nested JSON objects. To store a JSON structure, serialize it as a string and have consumers parse it; for common governance metadata, prefer flat, easily searchable keys.

### 3.3. Namespacing label keys

To prevent key collisions across teams, use a reverse-DNS prefix controlled by your organization:

```text
com.example.team=platform
com.example.service=orders-api
com.example.owner=infra
com.example.release.channel=staging
```

For standard image metadata, use community/OCI-standardized keys such as `org.opencontainers.image.*`.

Never invent keys under namespaces reserved by Docker, such as `com.docker.*` or `io.docker.*`. Keys like `com.docker.compose.*` are metadata managed by Compose when creating containers; avoid overwriting them in ways that confuse tooling.

Maintain an organizational **label dictionary**: key names, meanings, valid values, owners, and update processes. Avoid having one team write `com.example.env=prod` while another writes `com.example.environment=production`, causing filter scripts to miss objects.

### 3.4. Inheriting and overriding labels

If a base image defines labels, derived images **inherit** them. When a child Dockerfile declares the same key, the new value overrides the inherited one in the final config.

```dockerfile
FROM alpine:3.21
LABEL com.example.component="base"
LABEL com.example.component="worker"
```

The final image holds `worker` for `com.example.component` (there are not two independent values for one key). Avoid redefining the same key repeatedly without reason, as it clutters build history.

**Multi-stage note:** `COPY --from=build ...` transfers **selected files** from `build`, without automatically copying labels from that stage into the final image. To attach traceability labels to the released artifact, ensure they appear in the **final stage** or are inherited from the final stage's base.

## 4. Common OCI labels for identification and traceability

The `org.opencontainers.image.*` key set gives tools a consistent vocabulary for describing artifacts. Common keys:

| Key | Suggested meaning | Example |
| --- | --- | --- |
| `org.opencontainers.image.title` | Human-readable image/app name | `orders-api` |
| `org.opencontainers.image.description` | Short description | `HTTP API for orders` |
| `org.opencontainers.image.version` | Project-defined release version | `1.4.2` |
| `org.opencontainers.image.revision` | Source revision, typically Git commit | `a2b3c4d...` |
| `org.opencontainers.image.source` | URL to source code or project | `https://example.com/team/orders-api` |
| `org.opencontainers.image.created` | Artifact creation timestamp, typically RFC 3339 | `2026-11-30T00:00:00Z` |
| `org.opencontainers.image.licenses` | License identifier per standard convention | `Apache-2.0` |
| `org.opencontainers.image.documentation` | URL to usage documentation | `https://example.com/docs/orders-api` |
| `org.opencontainers.image.authors` | Authors/contact team | `Platform Team` |
| `org.opencontainers.image.vendor` | Vendor or publishing organization | `Example Organization` |

URLs and names in this table are illustrative examples. Do not assume they point to real documentation, repositories, or services.

### OCI labels differ technically from OCI annotations

These OCI key names are commonly **used as Dockerfile labels** inside `Config.Labels`. In the OCI ecosystem, the same key names can also appear as **annotations** on a manifest, index, or descriptor depending on publishing tooling. **Image config labels and manifest/index annotations reside in different metadata locations.**

This means:

- `docker image inspect ... .Config.Labels` reads **labels in the config of the image held by Docker Engine**.
- Tools inspecting OCI manifests/indexes in a registry may read **annotations** instead, or may not display config labels identically.
- Setting `LABEL org.opencontainers.image.revision=...` in a Dockerfile **does not guarantee** every manifest annotation carries the same key.
- Verify whether downstream tooling reads **config labels**, **annotations**, or **attestations** before designing your pipeline.

### What metadata should you store?

A minimal, practical traceability set:

```dockerfile
LABEL org.opencontainers.image.title="orders-api" \
      org.opencontainers.image.version="1.4.2" \
      org.opencontainers.image.revision="a2b3c4d" \
      org.opencontainers.image.source="https://example.com/team/orders-api" \
      com.example.team="platform"
```

`version` and `revision` answer different questions. Multiple commits can share one release candidate version; a tag can be moved; an image digest identifies a single exact artifact. Never rely on a version label string in place of digest pinning/verification.

## 5. Automatically injecting version and Git revision from build pipelines

Manually typing commit hashes into Dockerfiles is error-prone during releases. In practice, extract `version`, `revision`, and `created` in CI and pass them into the build as **non-sensitive build arguments**.

Example Dockerfile:

```dockerfile
FROM alpine:3.21

WORKDIR /app
COPY hello.sh ./hello.sh
CMD ["sh", "/app/hello.sh"]

ARG BUILD_VERSION=dev
ARG VCS_REF=unknown
ARG BUILD_DATE=unknown

LABEL org.opencontainers.image.title="hello-metadata" \
      org.opencontainers.image.description="Docker LABEL training" \
      org.opencontainers.image.version="${BUILD_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.source="https://example.com/team/hello-metadata" \
      com.example.team="platform"
```

Example passing values from Bash inside a valid Git repository working directory:

```bash
REVISION="$(git rev-parse HEAD)"
DATE_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

docker build \
  --build-arg BUILD_VERSION=1.4.2 \
  --build-arg "VCS_REF=$REVISION" \
  --build-arg "BUILD_DATE=$DATE_UTC" \
  -t hello-metadata:1.4.2 .
```

This is a **workflow template** that works only once `hello.sh` and Dockerfile exist, Git is available, and the current directory is a valid repository. On PowerShell, shell variable expansion differs.

When Dockerfile evaluates `LABEL`, the frontend substitutes variables declared via `ARG`/`ENV`. `ARG` serves build-time values and does not automatically become a runtime environment variable; **however, its value is persisted in label metadata and other build outputs**. Use only public or disclosable data.

### Never pass secrets through `ARG` or `LABEL`

Never do this:

```dockerfile
# Do not follow: saves sensitive data inside image metadata.
ARG API_TOKEN
LABEL com.example.api-token="${API_TOKEN}"
```

Anyone permitted to read image config on the local Engine or registry can view the token; metadata may also be ingested by scanners, logs, and artifact inventories. For build-time secrets, use **BuildKit secret mounts / SSH mounts** safely and never persist values into final outputs.

If a token was accidentally put into a published image's label, editing the Dockerfile or deleting the tag is not enough: **revoke/rotate the credential**, audit where the image was pulled/replicated, and publish a clean artifact.

### Labels can also be passed via the build command

Some workflows avoid editing the Dockerfile just to attach build metadata:

```bash
docker build \
  --label com.example.pipeline="ci" \
  --label com.example.release.channel="candidate" \
  -t hello-metadata:candidate .
```

`docker build --label` sets labels on the **output image**, useful when CI injects per-run metadata. Dockerfile labels and CLI labels should be aligned to avoid key conflicts or inconsistent values. If the same key appears in both places, verify the **final built image** rather than assuming precedence across all frontends/builders.

## 6. Distinguishing image labels from container labels

**Image labels** belong to the image artifact's metadata. **Container labels** belong to the configuration of each container instance created from that image. These two sets inherit, yet are not identical.

| Question | Image labels | Container labels |
| --- | --- | --- |
| Where configured? | Dockerfile `LABEL` or `docker build --label` | `docker run --label`, `--label-file`, Compose service `labels:` |
| Which command inspects them? | `docker image inspect` | `docker container inspect` |
| Attached to what object? | Template image | Specific container instance |
| Change on `docker restart`? | Image does not change | Does not auto-update from edited Dockerfile/Compose |
| Updated on image rebuild? | Updates new image's metadata | Old containers do not pull in new labels |
| Suitable for runtime environment details? | Keep to relatively stable artifact attributes | Better suited for deployment environment, instance, or project |

Example image with label:

```dockerfile
LABEL org.opencontainers.image.version="1.4.2"
```

When creating a container:

```bash
docker run -d \
  --name app-instance \
  --label com.example.environment="staging" \
  --label com.example.deployment="release-42" \
  nginx:alpine
```

This example uses `nginx:alpine`, so it **does not automatically include the version label from the Dockerfile snippet above** unless the real Nginx image sets a matching label. The goal is to illustrate labels attached at container creation; always inspect explicitly rather than treating the two snippets as the same image.

```bash
docker image inspect --format \
  '{{json .Config.Labels}}' \
  nginx:alpine

docker container inspect --format \
  '{{json .Config.Labels}}' \
  app-instance
```

Image labels are normally copied onto the container at creation; `docker run --label` adds new keys or overrides matching keys on the created container. Editing labels on a rebuilt image **does not sync back into existing containers**.

**There is no general `docker update --label` command to arbitrarily edit all labels of an existing container.** To update labels from official config, you normally **recreate the container**. `docker rename` only changes the administrative name, and `docker restart` restarts the same container's process.

### Label scope differs from image tag scope

- An image can carry one or more tags pointing to the same image ID.
- Image labels reside in that image's config; re-tagging with `docker tag` does not alter Dockerfile labels.
- Containers have individual IDs/names; use labels to group instances by service/team/release, while still identifying individual instances by ID.
- The active Docker Engine or context determines which object store is queried. Two different hosts can run containers with identical names and labels that are completely separate instances.

## 7. Observing labels with the Docker CLI

### 7.1. View all image labels

```bash
docker image inspect --format \
  '{{json .Config.Labels}}' \
  hello-metadata:1.4.2
```

JSON formatting works well in automated checks; to read one specific key, use Go templates:

```bash
docker image inspect --format \
  '{{index .Config.Labels "org.opencontainers.image.version"}}' \
  hello-metadata:1.4.2

docker image inspect --format \
  '{{index .Config.Labels "org.opencontainers.image.revision"}}' \
  hello-metadata:1.4.2
```

If a key is missing, the template may print an empty string or missing-value representation; never silently treat `unknown` as a valid production commit.

### 7.2. Filter images by label

```bash
docker image ls \
  --filter "label=org.opencontainers.image.title=hello-metadata"

docker image ls \
  --filter "label=com.example.team"
```

Filters formatted `label=key=value` match key and value; `label=key` matches presence of the key. Commands query objects in the **local/active Docker Engine selected by the CLI**.

On machines with many images, label filters help categorize, though they do not prove an artifact is approved: whoever built the image could write any label key and value.

### 7.3. View container labels

```bash
docker ps -a \
  --filter "label=com.example.environment=staging"

docker container inspect --format \
  '{{json .Config.Labels}}' \
  app-instance
```

`docker ps` without `-a` shows only running containers, potentially missing stopped instances. Before stopping or deleting containers filtered by label, **verify exact IDs, context, and blast radius**. Never run bulk-delete scripts driven by unverified environment labels.

## 8. LABEL in Docker Compose and key differences

Compose can both **build images** and **create containers**, so labels in those two sections apply to different objects:

```yaml
services:
  api:
    build:
      context: .
      labels:
        org.opencontainers.image.title: "compose-api-image"
        com.example.build.team: "platform"
    image: compose-api:dev
    labels:
      com.example.environment: "lab"
      com.example.service: "api"
    command: ["sleep", "600"]
```

This config assumes a Dockerfile and build inputs exist in context `.`.

| Location in Compose | Labeled object | Purpose |
| --- | --- | --- |
| `services.api.build.labels` | **Built image** | Describes the artifact/image or build metadata |
| `services.api.labels` | **Container created for service** | Describes deployment environment and instance/service |
| `services.api.deploy.labels` | **Service metadata** in supporting deployment modes | Not synonymous with container labels on every platform |
| `com.docker.compose.*` | Labels managed by Compose across related objects | Links project/service; do not modify manually |

After creating a test project, verify with:

```bash
docker compose config
docker compose up -d --build

docker image inspect --format \
  '{{json .Config.Labels}}' \
  compose-api:dev

docker compose ps
```

To inspect a Compose service container's labels, find its container ID:

```bash
docker compose ps -q api
```

Then pass that ID to:

```bash
docker container inspect --format \
  '{{json .Config.Labels}}' \
  CONTAINER_ID
```

`CONTAINER_ID` is a placeholder; substitute the real ID from the previous command. When finished with the test project:

```bash
docker compose down
```

`down` removes project containers and networks, so never run it on user-serving projects without checking impact.

**Note:** after editing `build.labels` or Dockerfile labels, `docker compose restart` **does not** rebuild or swap the container's image. Run a build-and-recreate workflow (`docker compose up -d --build`, plus `--force-recreate` when assessed as necessary). Keep stateful data in volumes or durable storage when containers may be recreated.

## 9. Hands-on: identical filesystem, different metadata

This lab illustrates evidence rather than rote memorization:

1. Build image v1 with version/revision labels.
2. Build image v2 with **identical filesystem files**, changing only label values.
3. Compare **image IDs**, **`RootFS.Layers`**, and label sets.
4. Start a container with an extra environment label and compare container metadata with image metadata.

**Prerequisites:** Docker CLI, Docker Engine/BuildKit running Linux containers, ability to pull `alpine:3.21`. Work in a dedicated lab folder. Names `label-lab:*` and `label-lab-run` are for this exercise; pick distinct names if they collide with existing resources.

### Step 1 — Create app file and Dockerfile

Create `hello.sh`:

```sh
#!/bin/sh
printf 'Hello from LABEL lab\n'
```

Create `Dockerfile`:

```dockerfile
FROM alpine:3.21

WORKDIR /app
COPY hello.sh ./hello.sh
CMD ["sh", "/app/hello.sh"]

ARG BUILD_VERSION=dev
ARG VCS_REF=unknown

LABEL org.opencontainers.image.title="label-lab" \
      org.opencontainers.image.description="Docker metadata example" \
      org.opencontainers.image.version="${BUILD_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.source="https://example.com/team/label-lab" \
      com.example.team="platform"
```

Create `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.key
*.pem
*.log
```

Here `LABEL` sits near the end so metadata updates do not disturb file-copying steps. `ARG` holds build-time values. Never pass passwords, API keys, or private keys via `ARG`.

### Step 2 — Build image v1

```bash
docker build \
  --build-arg BUILD_VERSION=1.0.0 \
  --build-arg VCS_REF=lab-revision-a \
  -t label-lab:v1 .
```

Inspect:

```bash
docker image inspect --format \
  'id={{.Id}}' label-lab:v1

docker image inspect --format \
  '{{json .Config.Labels}}' label-lab:v1

docker image inspect --format \
  '{{json .RootFS.Layers}}' label-lab:v1

docker image history label-lab:v1
docker run --rm label-lab:v1
```

`docker run` should print `Hello from LABEL lab`. `hello.sh` lives in the filesystem, while labels live in config inspect output.

### Step 3 — Change only labels when building image v2

Without editing `Dockerfile` or `hello.sh`, change only the two build arguments:

```bash
docker build \
  --build-arg BUILD_VERSION=1.1.0 \
  --build-arg VCS_REF=lab-revision-b \
  -t label-lab:v2 .
```

Compare:

```bash
docker image inspect --format \
  'id={{.Id}} labels={{json .Config.Labels}}' \
  label-lab:v1

docker image inspect --format \
  'id={{.Id}} labels={{json .Config.Labels}}' \
  label-lab:v2

docker image inspect --format \
  '{{json .RootFS.Layers}}' label-lab:v1

docker image inspect --format \
  '{{json .RootFS.Layers}}' label-lab:v2
```

Provided the build inputs and base image didn't change:

- `org.opencontainers.image.version` and `revision` **differ**.
- Image config/ID **should differ** because config metadata changed.
- Filesystem layer DiffIDs **should remain identical**, since no `COPY` or `RUN` filesystem output changed.

If results differ from expectations, check whether the base image changed, builder/platform differences, non-deterministic steps, or actual build inputs.

### Step 4 — Add container-specific labels

```bash
docker run \
  --name label-lab-run \
  --label com.example.environment="training" \
  --label com.example.deployment="exercise-01" \
  label-lab:v2
```

The container exits right after printing the message, yet persists because `--rm` was omitted. Inspect:

```bash
docker container inspect --format \
  'id={{.Id}} labels={{json .Config.Labels}}' \
  label-lab-run

docker ps -a \
  --filter "label=com.example.environment=training"
```

Result: labels from image v2 appear on the container alongside the two instance labels passed at `docker run`.

### Step 5 — Prove labels do not change on restart

Since the script exits quickly, use `docker start` to re-run the stopped container:

```bash
docker start -a label-lab-run

docker container inspect --format \
  '{{json .Config.Labels}}' label-lab-run
```

The container still carries the labels set **at creation time**. It does not pull in updated metadata if you later rebuild the image or edit the Dockerfile. For long-running services, the same holds on `docker restart`.

### Step 6 — Clean up lab resources

```bash
docker rm label-lab-run
docker image rm label-lab:v1 label-lab:v2
```

Remove only the exercise's container and image tags. If a container still references an image, Docker refuses deletion; never reflexively add `-f` or wipe all images on the machine.

## 10. LABEL, image tags, digests, and supply chain evidence

### 10.1. Do not treat labels as immutable identifiers

| Artifact property | What it tells you | Limitations |
| --- | --- | --- |
| Image tag: `orders-api:1.4.2` | Version name managed by registry/user | Tags can be repointed to another image |
| Image config ID | Digest of config metadata in standard image layout | Not identical to manifest/OCI index digest |
| Manifest or index digest | Digest of the corresponding manifest/index artifact | Know the target platform for multi-arch images |
| `org.opencontainers.image.version` | Version self-declared by builder | Does not verify source or artifact |
| `org.opencontainers.image.revision` | Revision recorded in metadata | Could be mistyped or spoofed |
| SBOM | Software bill of materials generated/scanned for the artifact | Must verify quality and binding to exact artifact |
| Provenance/attestation | Evidence about the build process per supported format/tooling | Must verify signer, source, and contents |
| Artifact signature | Cryptographic verification over referenced content | Requires trust policy for signing keys/identities |

A release can carry readable tags and version labels, yet deployment records should log **digests**, registry sources, platforms (OS/architecture), and build provenance. A single multi-arch tag can resolve to different platform-specific manifests/configs.

### 10.2. Labels assist linking; they do not replace attestation

Suppose labels claim:

```text
org.opencontainers.image.source=https://example.com/team/orders-api
org.opencontainers.image.revision=abc123
org.opencontainers.image.version=1.4.2
```

Anyone building another image could write those exact same three strings. To verify an image truly came from that commit, tie the artifact digest to a controlled pipeline, builder identity, provenance/attestations, or cryptographic signatures per org policy.

A label `com.example.security.approved=true` **must never be trusted as certification** when whoever builds the image can write `true`. Enforcement gates must verify trusted external evidence rather than reading self-attested labels inside the evaluated artifact.

### 10.3. Metadata security

Never place in labels:

- Passwords, tokens, API keys, database credentials, or private keys.
- Personal data or unnecessary user identifiers.
- URLs embedding tokens or restricted internal access details.
- Full sensitive configs, certificates/credentials, or unnecessary system traces.

Label values surface in `docker image inspect`, `docker history --no-trunc`, registries, scanners, dashboards, and artifact inventories. Even when hidden from the container filesystem, labels **remain readable in metadata**. Anything meant to stay secret must never enter the image.

## 11. Common errors and troubleshooting

| Symptom | Possible cause | How to verify / fix |
| --- | --- | --- |
| `docker image inspect` missing new label | Inspecting old tag, failed build, or wrong Engine | Check image ID, tag, context, and build logs |
| `LABEL ...` visible in history yet no matching file exists | LABEL updates only config metadata | Read `.Config.Labels` instead of searching files |
| Changing version label changed image ID | Config digest changed, even if filesystem layers stayed identical | Compare `.Id`, `.RootFS.Layers`, and labels |
| Container keeps old labels after image rebuild | Old containers do not auto-refresh metadata from new images | Recreate container via deployment workflow |
| Label present in build stage vanished in final image | Multi-stage `COPY --from` does not copy labels across stages | Place labels in the final stage |
| `docker ps` filter fails to find container | Container stopped, wrong key/value, or wrong Engine | Use `docker ps -a`, inspect `.Config.Labels`, check context |
| Version/revision became `unknown` | Missing `--build-arg` or unset CI env var | Check variable source and build command |
| Label with spaces split improperly | Invalid Dockerfile quoting/escaping | Write `LABEL key="value with spaces"` |
| Edited Dockerfile yet image labels unchanged | Build cache, wrong Dockerfile/context, or inspecting wrong tag | Verify `-f`, context, and actual image ID |
| `docker compose restart` did not update labels | Restart neither rebuilds nor recreates | Run Compose build/up workflow properly |
| Label claims `production` yet container runs in test | Self-declared label doesn't reflect actual Engine scope | Verify context, deployment records, and CI identity |
| Tool reading OCI annotations misses Dockerfile labels | Config labels and manifest annotations are separate locations | Check which artifact metadata layer the tool reads |
| Commit traceability mismatches image | Wrong revision passed, tag overwritten, or unpinned source | Compare digests, source checkouts, and provenance |
| Credential leaked inside label | Secret baked into artifact metadata | Rotate credential, audit distribution scope, release clean image |

### Sequential troubleshooting order

When expected labels are missing:

1. **Check Docker context:** Is the CLI pointing at the intended Docker Engine?
2. **Check image ID/tag:** Did you build and inspect the right artifact?
3. **Check `.Config.Labels`:** Does the key exist with exact casing, dots, and value?
4. **Check build inputs:** Were `-f`, context, and build args correct?
5. **If multi-stage:** Were labels placed inside the stage emitting the final image?
6. **If Compose:** Did you intend image `build.labels` or instance `services.*.labels`?
7. **If registry/OCI:** Does the downstream tool read config labels or annotations? Do digest and platform match?

Never conclude "Docker lost my metadata" merely because one tool failed to find a key; first verify **which object and metadata layer** that tool reads.

## 12. CI/CD image labeling checklist

| Check item | Purpose |
| --- | --- |
| Use `org.opencontainers.image.*` or standardized internal namespaces | Reduces collisions and improves tool compatibility |
| Include `title`, `version`, `revision`, `source` when backed by verified data | Links images to releases and source code |
| Populate revision and timestamp from trusted pipelines, not manual typing | Prevents inaccurate metadata |
| Exclude all secrets, credentials, and personal data | Prevents leaks via image config |
| Place frequently changing labels near the end of builds where appropriate | Minimizes cache invalidation on costly steps |
| Distinguish image labels from runtime container labels | Avoids mixing artifact properties with deployment instance metadata |
| Check the final stage in multi-stage builds | Ensures metadata ships on the released image |
| Record tag, digest, platform, builder, and revision together | Strengthens traceability |
| Combine with SBOMs, provenance/attestations, and signatures per policy | Verifies origin with independent evidence |
| Never use self-declared labels for security approvals | Prevents trusting unverified claims on the evaluated artifact |
| Run `docker image inspect` and verify artifacts post-build | Catches empty build args or wrong metadata |
| Recreate containers when applying updated images/labels | Avoids assuming restart updates configuration |

## 13. Self-check questions

1. Where does `LABEL` in a Dockerfile store data: filesystem layers or image config?
2. Why can changing one `LABEL` change the image ID even when file contents stay identical?
3. How do `LABEL` and `ENV` differ in purpose and container runtime availability?
4. Why namespace an organization's custom label keys?
5. How do `org.opencontainers.image.version` and `org.opencontainers.image.revision` answer different questions?
6. Are label metadata in Docker image config the exact same thing as OCI manifest annotations?
7. A Dockerfile sets `LABEL` in a build stage, then uses `COPY --from` into the final stage: do the labels copy over automatically?
8. Why can `ARG VCS_REF` suit passing a Git revision, yet should never be used to pass an API token?
9. When is `docker build --label` used? What should you verify if both the Dockerfile and CLI set the same key?
10. How do image labels differ from container labels, especially after container creation?
11. In Compose, which two distinct objects do `build.labels` and `services.api.labels` attach to?
12. Which objects do `docker image ls --filter label=...` and `docker ps -a --filter label=...` inspect?
13. Why doesn't `docker compose restart` update labels on existing containers?
14. If an image carries clean `source`, `revision`, and `version` labels, is that sufficient proof it was built from that repository?
15. When publishing multi-architecture images, why must you understand index digests vs. platform manifest digests?
16. If a secret was accidentally written into a pushed image's label, what must be done beyond deleting the tag?
17. Why shouldn't `com.example.security.approved=true` serve as the sole basis of an authorization policy?
18. Which details and evidence should be recorded to trace images deployed across multiple Docker Engines?

**Remember:** `LABEL` stores key–value pairs in **image config** to identify images and describe apps, versions, and source origins. Use consistent OCI keys and internal namespaces, inject revision/version from pipelines, verify with `docker image inspect`, and distinguish **image labels**, **container labels**, and **OCI annotations**. Labels aid traceability, yet **do not prove authenticity on their own**; secure deployments still require digests, trusted builds, SBOMs/provenance/signatures per policy, and zero secrets in metadata.
