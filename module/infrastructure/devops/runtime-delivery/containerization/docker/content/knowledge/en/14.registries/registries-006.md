# Mutable tags and choosing digest-based deployment

When deploying a Docker image, a name like `registry.example.com/team/api:1.4.0` is easy to read: the development team knows which application and version are requested. However, **a tag is a mutable reference name that can be reassigned**, not proof that image content is forever immutable. Two pulls of the same tag at different times can receive **two different artifacts** if someone with repository access pushed a new build to that tag.

By contrast, a **digest** such as `sha256:...` is a content-based identifier of an object in a registry. For a known manifest or image index, referencing by digest requests **that exact object** instead of resolving a potentially moving tag name. This is the foundation for verifiable deployments, incident investigation, rollbacks, and supply chain governance.

This lesson belongs to the **Registry** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. The focus is distinguishing tags from digests, understanding image manifests/indexes in Docker/OCI, and using `docker pull`, `docker image inspect`, `docker buildx imagetools inspect`, Docker Compose, and CI/CD pipelines to **select specific artifacts**. These concepts connect with Docker Engine, Dockerfile/BuildKit, multi-platform builds, image source control, and security operations.

## 1. What components make up an image name?

A Docker image reference typically takes the form:

```text
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY[:TAG]
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY@sha256:DIGEST
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY:TAG@sha256:DIGEST
```

Examples:

```text
nginx:stable-alpine
docker.io/library/nginx:stable-alpine
registry.example.com/team/api:1.4.0
registry.example.com/team/api@sha256:<actual-digest>
registry.example.com/team/api:1.4.0@sha256:<actual-digest>
```

Strings inside angle brackets are **illustrative notation**, not real digests you can pull. A valid SHA-256 digest is formatted as `sha256:` followed by **64 hex characters**. Retrieve real digests from a registry following the hands-on steps below.

| Component | Meaning | Stability |
| --- | --- | --- |
| Registry hostname/port | Where images are stored and served | Depends on DNS, infrastructure, and access permissions |
| Namespace/repository | Group of artifacts sharing a name in the registry | Logical name; can hold multiple tags and digests |
| Tag `:1.4.0`, `:stable`, `:latest` | Friendly label pointing to a manifest or index | **Can be reassigned** if registry/policy allows |
| Digest `@sha256:...` | Content-based identifier of a manifest or index object | Identical content yields identical digest; cannot be arbitrarily repointed to different content |
| Platform `linux/amd64`, `linux/arm64` | Requested OS and architecture variant | Determines which specific manifest/binary is chosen when an index spans multiple platforms |

**Tag `latest` does not mean "the newest image chronologically."** It is simply an ordinary tag named `latest`, selected by default when a Docker reference omits both tag and digest where applicable. It guarantees neither that the publisher keeps it updated nor quality or stability.

## 2. How can a tag change?

Suppose a registry currently stores:

```text
registry.example.com/team/api:stable
                         |
                         +--> digest A (image of release 1.4.0)
```

The next day, a pipeline pushes release 1.4.1 to the same tag:

```text
registry.example.com/team/api:stable
                         |
                         +--> digest B (image of release 1.4.1)
```

The tag is still `stable`, yet **its target has changed**. If operations only recorded `api:stable` in a ticket, that string alone cannot reveal **what content was running at the time of an incident**.

```mermaid
flowchart LR
    T["Tag :stable<br/>mutable reference name"] -->|"Time T1"| A["Manifest/index A<br/>sha256:AAAA..."]
    T -->|"Time T2"| B["Manifest/index B<br/>sha256:BBBB..."]
    D["Reference @sha256:AAAA..."] --> A
```

### 2.1. Why do tags get updated?

- Development teams use channel tags like `stable`, `beta`, `main`, or `latest`.
- CI pushes repeatedly to the same branch/commit tag or a rebuilt artifact.
- Workflows replace an image after patching a vulnerability or swapping dependencies while keeping the marketing version number.
- Operators manually retag and push a different artifact.
- The repository has not enabled a policy blocking tag overwrites.

Even an apparently "fixed" tag like `1.4.0` can be reassigned if the registry permits it. Semantic versioning is a **naming convention**, not an immutability enforcement mechanism.

### 2.2. When can a tag genuinely not be overwritten?

Some registries support **immutable tag policies** or mechanisms rejecting updates to existing tags. This is a useful control, but you must verify the policy on the **actual repository**; never assume every registry, organization, or tag is immutable.

Even with immutable tags enabled, distinguish:

- **Preventing tag overwrites** is a registry governance policy.
- **Unchanging content for the same digest** is a property of content-based identification.
- **Whether an artifact remains stored and pullable forever** still depends on retention, deletion, garbage collection, permissions, and registry availability.

Digest pinning and immutable-tag policies **complement each other** rather than being mutually exclusive.

## 3. What is a digest? Do not confuse three hash types

Docker/OCI uses content-addressed objects. A manifest references an image config and layers via their respective digests; an image index references platform-specific manifests.

```mermaid
flowchart TD
    I["Image index<br/>sha256:index-digest"] --> M1["Manifest linux/amd64<br/>sha256:manifest-amd64"]
    I --> M2["Manifest linux/arm64<br/>sha256:manifest-arm64"]
    M1 --> C1["Image config<br/>sha256:config-amd64"]
    M1 --> L1["AMD64 layers<br/>separate digest per layer"]
    M2 --> C2["Image config<br/>sha256:config-arm64"]
    M2 --> L2["ARM64 layers<br/>separate digest per layer"]
```

| Digest type | Object identified | Where is it typically seen? |
| --- | --- | --- |
| **Image index digest** | JSON content of the OCI image index / Docker manifest list containing multiple manifest references | Top-level digest in `buildx imagetools inspect` for a multi-platform tag |
| **Image manifest digest** | Manifest content for one image/platform; contains config and layer references | Each `Manifests` entry in an image index, or top-level digest of a single-platform image |
| **Image config digest** | Image config JSON content: entrypoint, env, metadata, rootfs diff IDs, etc. | `docker image inspect .Id` is usually the hash of the local image config |
| **Layer digest** | Layer blob content per media type/storage format | `layers[].digest` fields inside a manifest |

**Important:** `docker image inspect --format '{{.Id}}'` and the digest used in `repository@sha256:...` **do not necessarily match**. `.Id` is usually the **image config digest**, whereas `repository@sha256:...` typically expects the **manifest or image index digest on the registry**. Sharing the `sha256:` prefix does not mean they identify the same type of object.

### 3.1. What does a digest guarantee?

When the registry returns the manifest/index matching the requested digest and the client verifies content via supported mechanisms, referencing by digest protects against a **tag silently repointing to another manifest/index**.

However, a digest **does not by itself prove**:

- Which source code built the image, by whom, or on a trusted builder.
- That components inside the image are free of vulnerabilities or malware.
- That the image will run properly in every environment.
- That the registry still retains the artifact for future pulls.
- That runtime config, secrets, volumes, networking, and deployment policies are right.
- That two builds from the same source will always yield the same digest: timestamps, dependencies, build arguments, metadata, attestations, and manifest serialization can vary.

**Digest pinning controls consistency of the referenced artifact, not proof of provenance or safety.** For stronger assurance, combine provenance verification, signatures, SBOMs, vulnerability scanning, builder policies, and pre-release testing.

### 3.2. Does a manifest/index digest equal a filesystem hash?

A manifest digest is not simply the SHA-256 of all unpacked files inside a container. A manifest is a metadata object referencing configs and layers, while each blob has its own digest.

Consequently, changing metadata, manifest representation, index members, attestations, or re-exporting in another format can change the digest **even if certain filesystem layers are identical**. When promoting an image across registries, verify the digest at the **target** registry rather than blindly copying the source registry's digest and assuming identical representation.

## 4. Why can tag-based deployment cause drift?

Consider two Docker hosts at different times:

| Time | Action | Possible outcome |
| --- | --- | --- |
| 09:00 | Host A pulls `api:stable` | Receives manifest/index A |
| 10:00 | Registry updates `api:stable` | Tag now points to B |
| 11:00 | Host B pulls `api:stable` | Receives manifest/index B |
| 12:00 | Host A still runs container created at 09:00 | Still runs the earlier image, does not auto-switch to B |

Two hosts can both declare `api:stable` while running two different artifacts. A subsequent `docker pull` on Host A **does not automatically replace the running binary** in the existing container. That container was created with a specific image; an intentional instance update/recreation process is needed to apply a new artifact.

### 4.1. Pull policies do not replace digest pinning

| Usage | Behavior to understand |
| --- | --- |
| `docker run IMAGE:TAG` | May use a local image or pull per CLI/runtime policy; does not guarantee re-resolving the tag |
| `docker run --pull=always IMAGE:TAG` | Requests checking/re-pulling the reference before creating the container, **still subject to whatever the tag currently points to** |
| `docker pull IMAGE:TAG` | Fetches whatever the tag resolves to at pull time; does not update existing containers |
| `docker pull IMAGE@sha256:DIGEST` | Requests the object with the specified digest; updating a tag does not change the requested object |
| `docker compose up -d` | Applies Compose configuration per policy and current state; updates require explicit pull/recreate control |
| Orchestrators using mutable tags | Can experience drift across instance creations; pull policy does not swap images on running instances |

In production, **image update schedules**, **rollout timing**, and **rollback mechanisms** must be deliberate actions. Merely repointing a tag in a registry and expecting all containers to update automatically misunderstands the deployment lifecycle.

## 5. Safe hands-on: looking up digests on a public registry

This section **reads public information only**—no push and no production credentials needed. Prerequisites: working Docker CLI/Buildx, registry connectivity, and permission to run metadata inspection commands.

### Step 1. Inspect tag details using Buildx

```bash
docker buildx version
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Output generally looks like:

```text
Name:      docker.io/library/alpine:3.21
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:<index-digest>

Manifests:
  Name:      docker.io/library/alpine:3.21@sha256:<amd64-digest>
  Platform:  linux/amd64
  ...
  Name:      docker.io/library/alpine:3.21@sha256:<arm64-digest>
  Platform:  linux/arm64
```

This is an **illustrative output structure**, not real digest values. `MediaType` may be OCI or Docker manifest list; variants and associated metadata depend on the published image. For a multi-platform image index, the **top Digest** is the **index digest**, while each entry under `Manifests` has a digest for a specific platform.

### Step 2. Obtain a real digest without guessing from tags

You can read the `Digest` field from the output above, or if `jq` is installed, use the JSON formatting supported by Buildx docs:

```bash
docker buildx imagetools inspect \
  docker.io/library/alpine:3.21 \
  --format '{{json .Manifest}}' | jq -r '.digest'
```

This extracts the digest of the object inspected by Buildx. If your CLI version or schema differs, use the default output and read the exact digest per that version's documentation; never substitute `docker image inspect .Id`.

Once you have the real digest, store it in a shell variable in your lab environment:

```bash
# REPLACE the entire placeholder string below with the actual digest just retrieved:
DIGEST='sha256:<actual-64-hex-characters>'
REF="docker.io/library/alpine@$DIGEST"

printf '%s\n' "$REF"
```

Angle brackets are only a placeholder for learners to replace; **pulling with the placeholder will fail**. In CI systems, digests should be captured automatically with checks for exit status, format, and trusted source; never copy partial strings or proceed with deployment if the variable is empty.

### Step 3. Pull by digest

Once you have replaced the digest with a real value:

```bash
docker pull "$REF"
```

This requests Alpine by the recorded digest rather than asking the registry "where does tag `3.21` point right now?". If the registry no longer stores the object, you may get a manifest/digest not found error; pinning **does not guarantee indefinite retention**.

For a multi-platform image index, you can request a specific platform explicitly:

```bash
docker pull --platform linux/amd64 "$REF"
```

When pulling an index, Docker selects the manifest matching the specified platform and stores the image per the current image store's capabilities. If an image lacks that variant, the command may report `no matching manifest for linux/amd64` or an equivalent error.

### Step 4. Inspect the local image

```bash
docker image inspect "$REF" \
  --format 'Id={{.Id}} Os={{.Os}} Arch={{.Architecture}}'

docker image inspect "$REF" \
  --format 'RepoDigests={{json .RepoDigests}}'
```

`RepoDigests` may contain digest-based repository references known to local Docker. However:

- `.Id` is the image ID/config digest, **not a reliable substitute** for the manifest/index digest.
- `RepoDigests` output depends on how the image was pulled, the image store, platform, and local metadata. Do not rely on it as the sole source for determining the **top-level index digest** on the registry.
- To confirm which manifest/index a remote tag currently points to, prefer `docker buildx imagetools inspect` or appropriate Registry API tools.
- To prove the exact `linux/arm64` variant, inspect the platform of the corresponding manifest; index digest pinning selects variants but **does not turn every binary into multi-architecture**.

### Step 5. Test run and controlled cleanup

For a platform executable on your machine:

```bash
docker run --rm "$REF" cat /etc/alpine-release
```

The example runs only when `REF` holds a real digest and the runtime supports the pulled platform variant. On a different-architecture host or when the image store selected another variant, matching `--platform` or QEMU may be needed; never treat emulation as complete production proof.

When finished, you may **keep the image in local cache** for subsequent lessons. If you wish to clean up, check IDs/tags in use before deleting; never run commands that delete all images/volumes on a shared machine.

## 6. Deploying with repository@digest

### 6.1. Docker CLI

Suppose the release team has verified the real digest of `registry.example.com/team/api`. Deployment:

```bash
# Reference template; replace with a real digest.
docker pull registry.example.com/team/api@sha256:<verified-digest>

docker run -d \
  --name api-prod \
  --restart unless-stopped \
  -p 127.0.0.1:8080:8080 \
  registry.example.com/team/api@sha256:<verified-digest>
```

**Do not run verbatim:** `<verified-digest>` is invalid and `registry.example.com` is an illustrative host. In real systems, configure ports, user, volumes, env, secrets, resource limits, and network policies matching your application.

When pinned by digest, later tag updates on the registry **do not cause this reference to point to a new image**. To upgrade, the pipeline supplies a **new verified digest**, recreates instances, and verifies functionality. To roll back, redeploy the previous digest **provided the artifact is still retained and pullable**.

### 6.2. Writing tag and digest together

Docker supports the syntax:

```text
registry.example.com/team/api:1.4.0@sha256:<verified-digest>
```

In this reference, `:1.4.0` helps human readers recognize the release label, while **the digest decides which object is requested**. If tag `1.4.0` later points to another manifest, a reference with a digest **still targets the old object**; do not rely on unchecked tag-and-digest alignment to make claims.

For clarity and less confusion, many teams use **`repository@sha256:...`** in deployment configs and store tags/semver/commits in separate release metadata. If using both tag and digest together, validate their alignment at release time.

### 6.3. Docker Compose

A `compose.yaml` file can read the full image reference from an environment variable:

```yaml
services:
  api:
    image: $APP_IMAGE_REF
    restart: unless-stopped
    ports:
      - "127.0.0.1:8080:8080"
```

In Bash, only once you have a real digest:

```bash
export APP_IMAGE_REF='registry.example.com/team/api@sha256:<verified-digest>'

docker compose config
docker compose pull api
docker compose up -d --no-deps --force-recreate api
docker compose ps
```

**Step-by-step explanation:**

1. `APP_IMAGE_REF` is the **full reference** supplied by the release pipeline, not a `stable` tag needing further resolution.
2. `docker compose config` inspects the interpolated image reference; avoid printing entire configs to public logs if the stack contains sensitive data.
3. `docker compose pull api` fetches the artifact the variable points to. It does not immediately modify running containers.
4. `docker compose up -d --no-deps --force-recreate api` recreates the `api` service, which **impacts live traffic**. This is a lesson pattern and does not automatically ensure zero-downtime.
5. `docker compose ps` and health/business checks confirm the new service is working.

In production, establish readiness checks, rollout strategies, multiple replicas/load balancers where needed, backups, and fallback to the old artifact. Do not treat a simple `--force-recreate` pattern as a substitute for an SLA-compliant release plan.

**Confidentiality note:** a digest itself is not a secret. However, registry URLs, repositories, labels, and Compose configs can reveal internal system names; tokens/passwords must be managed via separate secret channels.

## 7. Building a CI/CD workflow: build → verify → lock digest → deploy

A release workflow can be structured as follows:

```mermaid
flowchart TD
    A["Source commit + Dockerfile + lockfile"] --> B["BuildKit/Buildx build image"]
    B --> C["Push artifact to staging registry"]
    C --> D["Read digest from registry"]
    D --> E["Verify platforms, scan, SBOM, provenance, tests"]
    E --> F{"Passes policy?"}
    F -->|No| X["Halt release, record evidence"]
    F -->|Yes| G["Write release record:<br/>commit, tag, digest, platforms"]
    G --> H["Update deployment spec<br/>repository@sha256:..."]
    H --> I["Rollout + check health/metrics"]
    I --> J{"Healthy?"}
    J -->|Yes| K["Complete, keep digest"]
    J -->|No| L["Roll back to previous digest"]
```

### 7.1. Build and push

Buildx example for a multi-platform image:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:build-20261130 \
  --push .
```

Requires a real Dockerfile, builder, and registry with push permissions supporting both platforms. Tag `build-20261130` is a **label to locate the build**, not an immutable identifier if registry policy allows overwrites.

After push, query the digest from the registry:

```bash
docker buildx imagetools inspect \
  registry.example.com/team/api:build-20261130
```

Release records should capture the **top-level index digest** if the goal is locking the full set of platforms. For single-platform images, the top-level digest may be a direct manifest.

### 7.2. Avoiding race conditions when looking up tags

A pipeline should never follow an uncontrolled sequence like:

```text
build A -> push :stable
           |
           +--> pipeline B overwrites :stable
                         |
                         +--> pipeline A queries :stable, gets B's digest
```

When multiple jobs publish to the same mutable tag, querying `:stable` afterward can return an artifact **not** produced by the current job.

Ways to reduce this risk:

- Use a unique temporary tag per commit/build run and **forbid overwrites** if supported by the registry.
- Capture the digest directly from push step metadata/output when supported, while **cross-checking against the registry**.
- Only promote an artifact already verified by digest; never "rebuild from equivalent source" and assume the digest matches.
- Restrict who can update `stable` and `prod` tags; record audit logs and prevent races.
- Write the digest into a reviewed release manifest or deployment specification instead of leaving the tag only in build logs.

### 7.3. Buildx metadata file

In Buildx pipelines, build output metadata can be written to a file:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --metadata-file ./build-metadata.json \
  -t registry.example.com/team/api:build-20261130 \
  --push .
```

Buildx metadata output may include **`containerimage.digest`** in supported build/export modes. Pipelines should parse this field using an appropriate JSON parser, validate it as a proper digest, cross-check the registry image, and store it in the release record. Other fields depend on Buildx/BuildKit version, exporter, and provenance settings.

Example command to read it (with `jq` installed):

```bash
jq -r '."containerimage.digest"' ./build-metadata.json
```

**Never proceed to deploy with an empty, `null`, or malformed digest variable.** A production pipeline must fail fast rather than falling back to `:latest` when a digest cannot be obtained.

### 7.4. Writing a release record

An illustrative record where fields must be populated with real results:

```yaml
service: api
source_commit: "<actual-git-commit>"
registry_image: "registry.example.com/team/api"
human_tag: "1.4.0"
image_index_digest: "sha256:<actual-index-digest>"
platforms:
  - linux/amd64
  - linux/arm64
status: verified
```

Do not confuse this record with a runnable Compose file; it describes **the artifact authorized for deployment**. A strong release system also preserves timestamp, builder, scan policies, signatures/provenance, approver or workflow, and post-rollout health results.

## 8. Multi-platform: pin the index digest or a manifest digest?

Suppose an image index contains two platforms:

```text
team/api@sha256:INDEX
    |
    +-- linux/amd64 -> sha256:MANIFEST_AMD64
    |
    +-- linux/arm64 -> sha256:MANIFEST_ARM64
```

### 8.1. Pinning the image index digest

```text
registry.example.com/team/api@sha256:<actual-index-digest>
```

This locks the **index object** and the manifest references recorded inside that index. When Docker on AMD64 and ARM64 pulls the pinned index, each host selects its matching platform variant.

Advantage: **one image reference for multi-architecture deployments**. However, verify that the index actually includes all required platforms and do not assume every descriptor in the index is a runnable image. Buildx can also embed attestation manifests with platform `unknown/unknown`; distinguish those from application runtime manifests.

### 8.2. Pinning a single-platform manifest digest

```text
registry.example.com/team/api@sha256:<actual-amd64-manifest-digest>
```

This requests the **specific manifest** for AMD64 (if the digest is an AMD64 manifest). It is useful when the deployment environment has only one platform or release policies track variants individually.

Trade-off: using that same AMD64 manifest reference on ARM64 can cause compatibility failures or fail to run; there is no automatic fallback to an ARM64 manifest from an AMD64 digest. In heterogeneous infrastructure, it usually makes more sense to pin the **index digest** and lock platforms/runtime settings as required.

### 8.3. Pre-deploy inspection example

```bash
docker buildx imagetools inspect \
  registry.example.com/team/api@sha256:<actual-index-digest>

docker buildx imagetools inspect \
  registry.example.com/team/api@sha256:<actual-index-digest> \
  --raw
```

The first command shows formatted details including digest and manifest/platform list. The second returns the raw manifest/index JSON; you can use a JSON parser to check `manifests[]`, `mediaType`, `platform`, and digests.

Do not assume a single `linux/amd64` line is enough: if deployment requires `linux/arm64`, verify the ARM64 manifest actually exists and was tested.

### 8.4. Cross-platform and rollback

When rolling back an AMD64/ARM64 deployment, revert to the **verified index digest of the older release** rather than just repointing `:stable` backward. With registry retention/GC, ensure the index and all manifests/layers it references **have not been deleted**.

If a pipeline re-pushes an index with different attestations or metadata, the index digest can change. That is **a new index artifact** even if individual platform manifests remain identical. Update release records and verify the exact digest after any promotion step.

## 9. Why digest pinning alone is not enough for supply chain security

### 9.1. A digest does not tell you who built the image

A malicious image still has a valid SHA-256 hash. Digests verify the bytes of an object, **not authorship or safety**. An attacker controlling a pipeline or registry can publish a malicious artifact with a new digest; if deployers accept unverified new digests, pinning will not stop a bad release.

Control layers to combine:

| Layer | Question |
| --- | --- |
| Digest pinning | Are we requesting the exact approved artifact? |
| Image signatures and verification policy | Was the artifact signed by a trusted identity/key? |
| Provenance/attestation | Are the build process, source, builder, and inputs transparent and valid? |
| SBOM/vulnerability scanning | Which components are packaged, and how are risks assessed? |
| Registry ACL/immutable tags | Who can push, overwrite tags, and delete artifacts? |
| Runtime policy | Does the image run non-root with proper privileges, secrets, resources, and networking? |
| Post-rollout testing/health | Is the application serving properly and able to roll back? |

### 9.2. Pinning base images in Dockerfiles

A build may reference a base image by tag:

```dockerfile
FROM python:3.13-slim
```

A base tag can be updated after upstream patches, changing subsequent build results. When strict input control is needed, pin the base image using a real registry digest:

```dockerfile
FROM python:3.13-slim@sha256:<verified-digest>
```

This locks the base artifact, yet **does not automatically pull new security patches**. Establish a periodic workflow to detect new base versions/digests, review changes, rebuild, test, and update pins. Pinning digests without an update process can leave an organization stuck on images with known CVEs.

With BuildKit multi-platform builds, know whether the pinned base digest is an index or a manifest. Pinning an AMD64-only manifest can break ARM64 builds; when using a multi-platform index, verify the target variants.

### 9.3. Provenance, signatures, and digests

Signature/provenance verification workflows typically use the **immutable digest as the identifier of the signed object**. Different tools and policy engines store, sign, and verify differently; do not assume seeing `@sha256:` in Compose means an image's signature has been verified.

If you select an artifact by digest yet deploy a different tag or digest at the final step, verification guarantees **no longer bind to the deployed artifact**. Carry the exact verified image reference from approval through rollout, re-verify ID/metadata post-deploy, and store evidence.

## 10. Registry governance: retention, mirrors, and promotion

### 10.1. Digest pinning does not guarantee artifact availability

A digest does not act as an "indefinite reservation" for an object on a registry. Depending on product and policies:

- Deleting or updating a tag may leave the old artifact unreferenced under retention rules.
- Garbage collection/retention may remove unkept manifests or blobs.
- A repository may be deleted, have permissions changed, or be reconfigured.
- Credentials/ACL or network failures can block pulls even if the digest still exists.

For rollback needs, set retention policies keeping artifacts **long enough** across environments and periodically verify pullability from the target registry. A release record containing a digest is not enough to restore service if the artifact can no longer be pulled.

### 10.2. Copying images to another registry

In enterprise setups, images are often promoted from a build registry to a production registry:

```text
Staging registry: team/api@sha256:SOURCE_DIGEST
                 |
                 +--> copy/promote
                              |
                              v
Production registry: team/api@sha256:DEST_DIGEST
```

Do not assume **`SOURCE_DIGEST` always equals `DEST_DIGEST`** just because it is logically "the same image." If the copy tool preserves raw manifest/index bytes and descriptors verbatim, the digest can stay identical; however, media-type conversion, annotation changes, index edits/attachments, reserialization, or index reconstruction will change the digest.

**Safe workflow:** copy artifacts using an appropriate tool, verify the digest and platforms on the **destination** registry, check signatures/provenance per policy, and then place the **destination digest** into deployment specs. If the artifact cannot be preserved identically as required, treat it as a change needing review rather than assuming "same digest."

### 10.3. Are tags still useful when using digests?

Yes. Tags remain very helpful for:

- Browsing releases and displaying friendly version names.
- Organizing channels like `candidate`, `stable`, `v1.4.0`.
- Helping developers pull/test images before locking an artifact.
- Driving testing and promotion steps in CI/CD.

A balanced approach: **tags for discovery, digests for verifiable deployment**. Avoid turning policy into "ban all tags"; the goal is ensuring mutable tags are never the **sole identifier** of production binaries.

## 11. Common issues and investigation

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Two hosts use `:stable` yet run different code | Tag changed between pulls or different local cache | Query registry digest, inspect container/image ID on each host |
| `docker pull :stable` yet container still runs old build | Pull does not update already created instances | Check creation time, `.Image`, recreate/rollout plan |
| Even with `--pull=always`, deploys lack reproducibility | Tag remains mutable; outcome depends on timing | Use approved `repository@digest` |
| `docker image inspect .Id` differs from registry `sha256` | Image config hash differs from manifest/index hash | Use `imagetools inspect` and distinguish digest types |
| `RepoDigests` missing or unexpected | Local image lacks registry metadata or different store/platform | Check pull source, builder/exporter, and registry manifest |
| Pinned index digest, yet ARM64 host fails to pull | Index lacks ARM64 manifest or unsupported runtime platform | Inspect `imagetools inspect`, check `manifests[].platform` |
| Digest pull fails with `manifest unknown` | Artifact deleted/GC'd, wrong repository, or wrong digest | Check retention, permissions, and registry namespace |
| Staging digest fails on production registry | Artifact not fully copied or index changed during promotion | Look up digest on **target registry** and re-verify |
| Pinned base image misses security patches | Digest fixed without an update process | Schedule upstream checks, scan/rebuild, and approve new digests |
| CI pushes tag then inspects a "strange" digest | Another job overwrote the tag in the meantime | Use unique/immutable build tags, metadata exporter, prevent races |
| `:latest` assumed to be the newest build | `latest` is just a regular tag | Check digest, release timestamp/policy, and provenance |
| Valid digest, yet image contains malware | Digest identifies content only, does not evaluate trust | Signatures, provenance, SBOM, scanning, and approval policies |
| K8s/Compose doesn't auto-run new build when tag changes | Existing instances do not swap executables automatically | Roll out/recreate per policy; verify live state post-update |
| Old image deleted, causing rollback to fail | Registry retention/GC did not keep pinned artifacts | Protect release digests and test pulls before emergencies |

### 11.1. Artifact verification checklist

```bash
# 1. Select the right daemon/context
docker context show

# 2. Check where the remote tag currently points
docker buildx imagetools inspect registry.example.com/team/api:stable

# 3. Verify the approved target digest exists
docker buildx imagetools inspect \
  registry.example.com/team/api@sha256:<approved-digest>

# 4. Inspect running containers and their metadata
docker ps -a
docker container inspect CONTAINER_NAME \
  -f 'Name={{.Name}} ImageID={{.Image}} ImageRef={{.Config.Image}}'

# 5. Inspect known local image
docker image inspect LOCAL_IMAGE \
  -f 'Id={{.Id}} RepoDigests={{json .RepoDigests}}'

# 6. Check logs and health after rollout
docker logs --tail 100 CONTAINER_NAME
```

Lines containing `registry.example.com`, `<approved-digest>`, `CONTAINER_NAME`, and `LOCAL_IMAGE` are templates to replace with real values. `.Config.Image` on a container stores the reference used at creation time, while `.Image` is typically the image config ID. Never rely on a **single field** to conclude a multi-step deployment/conversion/pull pipeline is running an exact registry index digest. Maintain the full chain: release record → registry digest → image ID/platform manifest → container instance → live test.

## 12. Self-check questions

1. **Is `:1.4.0` always immutable?** No; a registry can allow overwrites even when a tag looks like a fixed version.
2. **Does `:latest` automatically select the newest build?** No; it is an ordinary tag.
3. **What problem does `repository@sha256:...` solve?** It requests a specific manifest or image index by digest, avoiding reliance on mutable tags.
4. **Why does `docker image inspect .Id` usually differ from the registry digest?** One is the image config digest; the other is usually the manifest or index digest.
5. **Do you need to re-pull a digest if `:stable` updates?** Not unless you want new content; a pinned digest still requests the older object if retained by the registry.
6. **How does index digest pinning help AMD64 and ARM64 infrastructure?** A single index reference can lead to separate manifests for each platform.
7. **Does pinning an AMD64 manifest digest automatically convert it to ARM64 on ARM64 hosts?** No.
8. **Does digest pinning prove an image is malware-free?** No. Provenance, signatures, components, and tests must still be verified.
9. **Does `docker pull IMAGE:TAG` automatically replace running containers?** No. Rollout/instance recreation is required.
10. **Why can a digest-based rollback still fail?** The registry may have deleted/GC'd the artifact, or permissions/networking block access.
11. **After changing registries, should you reuse the source digest without checking?** No. Verify the digest and artifact at the destination registry.
12. **What should CI do if it cannot read the digest after pushing?** Halt deployment; never fall back to a mutable tag automatically.
13. **Why inspect per-platform metadata after a multi-platform push?** An index contains multiple descriptors, and not all descriptors are runnable images for the requested platform.
14. **How do you find out which index a remote tag points to?** `docker buildx imagetools inspect REPOSITORY:TAG` or the appropriate Registry API.
15. **Should tags be removed entirely from release workflows?** Not necessarily; tags are useful for discovery, while digests lock deployment artifacts.

## References

- [Docker Docs – Docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): pulling by tag/digest, examples of content-addressed images.
- [Docker Docs – Docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): assigning names/tags to images.
- [Docker Docs – Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): reading digests, manifests/indexes, and platforms from registries.
- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): image indexes and manifests across OS/architectures.
- [Docker Docs – Immutable tags](https://docs.docker.com/docker-hub/repos/manage/hub-images/immutable-tags/): example immutable tag policy on supported registries.
- [Docker Docs – Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--push`, `--metadata-file`, and exporters.
- [Docker Docs – Image digests](https://docs.docker.com/dhi/core-concepts/digests/): concept of identifying images by digest.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifests, image indexes, configs, and content descriptors.

**Mental model:** **A tag is a movable name**, **a digest is the content identifier of a manifest/index**, and **local image ID is usually the config digest**. In release workflows, use tags for communication and finding builds; after build/push, verify the **digest on the registry**, inspect platforms, security, and quality, and deploy **`repository@sha256:...`**. Pinning does not replace signatures, scanning, retention, or controlled rollouts; it guarantees deployment **requests the exact chosen artifact** instead of a tag that might change.
