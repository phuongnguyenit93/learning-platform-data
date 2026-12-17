# Distinguishing Mutable Tags from Content-Addressed Digests

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Image Design  
> **Topic:** Distinguishing Mutable Tags from Content-Addressed Digests  
>
> **Central Question:** A pipeline tested and scanned `registry.example.com/team/api:1.8.0`. Why can redeploying that exact same image string next week run **different content**? How do you pin an artifact with `sha256` while still receiving CVE updates and supporting multiple CPU architectures?

## 1. Learning Objectives

In container build, distribution, and runtime workflows, an **image reference** helps humans and tools locate an artifact. However, you must distinguish a **convenient lookup name** from a **content identifier**. An image tag like `latest` or `v1.8.0` is a name that a registry owner or anyone with push rights can reassign to new content. By contrast, a **digest** is a hash of the **bytes of a specific OCI/registry content object**, so when the object's content changes, its digest changes too.

This directly affects deployment repeatability, rollbacks, software supply-chain integrity, vulnerability scan results, SBOMs, image signatures, and incident response. Both reference forms are useful; **using the right form at the right stage** matters more than slogans like "always use latest" or "digests make everything safe."

After this lesson, learners can:

1. Write and read the three image reference forms: **repository**, **repository:tag**, and **repository@sha256:digest**.
2. Explain why **tags are mutable references**, even tags named `v1.8.0`, and why `latest` guarantees neither the newest nor the safest image.
3. Distinguish **manifest digest**, **multi-platform index digest**, **image config digest/Image ID**, **compressed layer digest**, and **DiffID**.
4. Accurately explain **content-addressability**, how it detects altered content, and the limits of a SHA-256 value.
5. Inspect tags/digests using Docker CLI and registry-reading tools without altering production images.
6. Analyze Dockerfile `FROM`, base-image pinning, and scenarios where building the same source pulls a different base image.
7. Understand how Kubernetes handles `image` by tag/digest and the role of `imagePullPolicy`, caching, and rollout behavior.
8. Design a **build → test → scan/SBOM → sign/attest → promote → deploy → rollback** chain bound to a single artifact identity.
9. Understand that **digest pinning does not equal signature verification, trusted origin, zero CVEs, or permanent pull availability**.
10. Build a checklist to control tag drift and digest mismatches across Docker, registries, Kubernetes, and CI/CD.

This lesson belongs to **DEVSECOPS_CONTAINER_SECURITY**: the entire image pipeline must connect to least-privilege image design, scanning/SBOMs, registry security, secrets, Pod policies, runtime monitoring, and incident response.

## 2. What Parts Make Up an Image Reference?

### 2.1. Common Forms

```text
<registry>/<namespace>/<repository>:<tag>
<registry>/<namespace>/<repository>@sha256:<digest>
<registry>/<namespace>/<repository>:<tag>@sha256:<digest>
```

These are **syntax templates**, not runnable strings. Illustrative examples:

```text
registry.example.invalid/payments/api:v1.8.0
registry.example.invalid/payments/api@sha256:<64-hex-digits>
registry.example.invalid/payments/api:v1.8.0@sha256:<64-hex-digits>
```

Meaning of components:

| Component | Role | Content-Addressed? |
|---|---|---|
| Registry hostname | Identifies the artifact storage service | No |
| Namespace/project | Administrative scope or repository group | No |
| Repository | Name of a collection of images/artifacts | No |
| Tag | Human-friendly label such as `dev`, `v1.8.0`, `stable`, `latest` | **No**; mapping can change |
| `sha256:<hex>` | SHA-256 hash of the referenced object | **Yes**, for that exact object/bytes |
| `@sha256:...` | Digest-based image reference replacing tag resolution | Requests the exact digest object |

When both **tag and digest** appear together in a runtime-supported reference, the digest is the content identifier determining which artifact is fetched; the tag serves as a mnemonic hint. Do not assume registries automatically verify that the tag currently points to that digest as a dual-lock across all tools.

### 2.2. Common Registry Examples

```text
alpine:3.21
docker.io/library/alpine:3.21
ghcr.io/organization/backend:release-2026-12-14
registry.internal.example.invalid/core/api:prod
```

Some tools default the registry/namespace if omitted. To avoid ambiguity when discussing provenance and production environments, record **full registry and repository paths** in artifact records.

**Note:** `registry.example.invalid` is a documentation hostname under the `.invalid` domain, not a real registry. Do not use it for logins or pushes.

### 2.3. What Happens If No Tag Is Specified?

In many Docker/Kubernetes workflows, an image reference without a tag is interpreted as equivalent to the `latest` tag. That is a **naming convention**, not a guarantee that the registry will select the newest release by timestamp, semantic version, or patch status. A repository may have a `latest` tag left un-updated for a long time, or an operator can point it to any arbitrary version.

## 3. A Tag Is a Name Mapping, Not a Hash

### 3.1. Model of a Tag Pointing to Content

A registry maintains a logical mapping:

```text
Repository: payments/api
Tag:        v1.8.0
Points to:  manifest/index with digest D1
```

If someone with tag-update privileges pushes again or alters the mapping:

```text
Repository: payments/api
Tag:        v1.8.0
Points to:  manifest/index with digest D2
```

The string **`payments/api:v1.8.0` is unchanged**, yet the content returned by the registry shifts from D1 to D2. D1 and D2 represent two distinct digests, not real SHA-256 values.

### 3.2. Tag Drift Diagram

```mermaid
flowchart TD
    T["Tag: payments/api:v1.8.0"] -->|"Monday"| M1["Manifest/index D1"]
    T -->|"Friday: tag reassigned"| M2["Manifest/index D2"]
    M1 --> C1["Config/layers of build A"]
    M2 --> C2["Config/layers of build B"]
    P["Deployment using tag only"] -. "Depends on resolution time and pull policy" .-> T
    F["Deployment using @sha256:D1"] -. "Requests exact object D1" .-> M1
```

**Core point:** a tag is a movable lookup pointer; a digest is bound to the content of the object it identifies. Changing a tag does not turn D1's bytes into D2's bytes.

### 3.3. Are Version Tags Always Immutable?

No. A tag shaped like a Semantic Version, such as `1.8.0`, `1.8.0-build.42`, or `release-2026-12`, **is still a tag**. Whether it can change depends on registry policy, push permissions, and release processes.

Some registries offer **immutable tag** policies that forbid overwriting an existing tag under configured conditions. That is a **registry-side control**, not an inherent immutability property of the tag string.

### 3.4. Tags Differ from Git Commits, Releases, and Build Times

| Value | What It Tells You | What You Must Not Infer |
|---|---|---|
| `api:main` | Conventional tag name for the main branch | Always the same artifact |
| `api:v1.8.0` | Team-conventional release label | Automatically prevents retagging |
| `api:git-a1b2c3d` | Tag appearing to represent a commit | Built from that commit without checking provenance |
| Git commit SHA | Content identifier of a Git commit | That the image was definitely built from that commit |
| Image digest | Content identifier of a specific image manifest/index's bytes | Valid source or absence of malware/CVEs |
| Signature/provenance | Can carry signer/builder attestations if verified | Guarantees the application has no vulnerabilities |

The correlation among Git commit, build job, image tag, and image digest must be **recorded and verified**, not taken solely on naming conventions.

## 4. What Is a Digest and Why Is It Called Content-Addressed?

### 4.1. Content Hashing Instead of Lookup by Name

A `sha256:...` value is the **cryptographic digest** of the exact bytes of an OCI or registry object. When two objects differ in bytes, under normal SHA-256 assumptions their digests are virtually certain to differ. This lets clients verify received content was not substituted with something not matching the requested digest.

A digest typically looks like:

```text
sha256:<64 hexadecimal characters>
```

Formal illustration:

```text
sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
```

This is a **dummy string illustrating format**, not a valid digest of any real image. Never put it in production manifests.

### 4.2. What Does a Digest Hash?

For an OCI image, multiple objects are content-addressed:

- **Image manifest** has its own digest.
- **Multi-platform image index/manifest list** has its own digest.
- **Image configuration JSON** has its own digest.
- **Layer blobs** each have their own digest.
- Accompanying metadata/attestation/artifact objects also have their own digests.

When saying "image digest," specify **which object** is being hashed. In registry references `repository@sha256:...`, the digest is usually the digest of the **manifest or image index** returned by the registry, not always Docker's `Image ID`.

### 4.3. Immutability: True Yet Incomplete

If you hold `repository@sha256:D1`, a content-addressable registry cannot swap D1's bytes for different bytes while preserving the same valid SHA-256.

However:

1. The registry can still **delete or garbage-collect** the object → pulling by D1 fails.
2. You could still have **pinned a malicious image by mistake** → stable digest, unsafe content.
3. CVEs for image D1 may be disclosed **after the pinning date** → unchanged digest, changed risk.
4. A digest does not prove **who built/pushed** it or whether **source code/CI pipeline** was approved.
5. A multi-platform manifest D1 can point to **different binaries per platform**, even though index D1 stays fixed.
6. Copying/converting artifacts between registries can **change representation bytes**, producing a new digest.

Thus, a digest is a **foundation of integrity/identification**, not a "safety certificate."

## 5. OCI Structure: Index, Manifest, Config, and Layers

### 5.1. Reference Path from Index to Layers

```mermaid
flowchart TD
    TAG["Repository:tag"] --> IDX["OCI image index / manifest list - digest I"]
    IDX -->|"linux/amd64"| A["Image manifest A - digest M-A"]
    IDX -->|"linux/arm64"| B["Image manifest B - digest M-B"]
    A --> CA["Image config A - digest C-A"]
    A --> LA["Compressed layer blobs A - digests L-A1, L-A2"]
    B --> CB["Image config B - digest C-B"]
    B --> LB["Compressed layer blobs B - digests L-B1, L-B2"]
```

This is a **multi-platform illustrative model**. A single-platform image can reference a manifest directly **without an image index**. A modern index can contain additional platform/attestation entries; do not assume every entry in an index is a runnable OS/architecture.

### 5.2. Table of Easily Confused Digests

| Concept | Object Hashed or Mapped | Where Typically Viewed | Usable as Registry Image Reference? |
|---|---|---|---|
| **Manifest digest** | Bytes of the JSON image manifest (per media type/serialization) | Registry, `buildx imagetools inspect` | Yes, when the registry holds that object |
| **Index digest** | Bytes of the JSON image index/manifest list | Multi-architecture registry, `imagetools inspect` | Yes; runtime selects child by platform |
| **Config digest** | Bytes of the JSON image configuration | OCI manifest `config.digest` | Usually not used instead of top-level manifest in `FROM` |
| **Docker image ID** | Usually content-addressable hash of image config | `docker image inspect ... --format '{{.Id}}'` | Do not confuse with registry manifest digest |
| **Compressed layer digest** | Bytes of stored/distributed layer blob | Manifest `layers[].digest` | Does not represent the whole image |
| **DiffID** | Hash of layer content **after decompression** | Image config `rootfs.diff_ids` | Not a registry manifest digest |
| **Tag** | Name bound to current manifest/index | Registry/CLI | Yes, but can be repointed |

Distinguishing layer digest from DiffID matters because identical uncompressed filesystem content can be compressed differently, yielding different **compressed blob digests**.

### 5.3. Why Does Docker Image ID Differ from RepoDigests?

The Docker Engine API defines the image's `Id` field as a digest computed from the **image config**, whereas `RepoDigests` holds repository reference digests tied to **image manifests**.

Both values may start with `sha256:`, yet **do not represent the same object**. Copying `.Id` from `docker image inspect` into `registry/repo@sha256:<Id>` may fail to pull because registries expect a top-level manifest/index digest.

How to inspect both distinctly:

```bash
docker image inspect alpine:3.21 --format '{{.Id}}'
docker image inspect alpine:3.21 --format '{{json .RepoDigests}}'
```

Pull the image first if the cache is empty. `RepoDigests` may be empty or not display the top-level index you expect for locally built images, depending on image store type or pull method; do not conclude "no digest exists" from a single field.

### 5.4. Bytes Matter More Than "Seemingly Identical Functional Content"

Manifest/index digests are computed over **exact bytes**. Changes such as:

- JSON field ordering/serialization of the object.
- Manifest media type.
- Order or set of descriptors.
- Layer compression/representation.
- Labels, annotations, image config, or timestamps.
- Index entries and attestation metadata under specific build/push methods.

...can produce a different digest even when the app appears functionally identical. Do not treat "two images have the same files inside" as proof that manifest digests must match.

Conversely, having the same digest for the same object proves **those object bytes match**, yet does not guarantee deployments on two different-architecture nodes run **identical binaries**, if the digest is an image index.

## 6. Multi-Platform Images: One Digest Can Select Multiple Binaries

### 6.1. Why Do Indexes Exist?

Systems may run:

- `linux/amd64` on x86-64.
- `linux/arm64` on ARM64.
- Other architectures or variants.

An **image index** stores a list of descriptors pointing to per-platform manifests. A client pulls by tag or index digest, then picks the manifest matching the runtime environment's **OS/architecture/variant**.

Illustrative model:

```text
registry.example.invalid/team/api@sha256:<INDEX_DIGEST>
    ├── linux/amd64 → manifest sha256:<AMD64_DIGEST>
    └── linux/arm64 → manifest sha256:<ARM64_DIGEST>
```

**Exact conclusions:**

- Pinning an **index digest** locks the **set of manifests/platform descriptors** the index points to.
- An amd64 node and an arm64 node can run **different image manifests** belonging to the same pinned index.
- Pinning a **single-platform manifest digest** locks that specific manifest object; it may not run compatibly on a different-architecture node.
- `--platform` and platform selection behavior must be verified, not used to pretend amd64 and arm64 binaries are identical.

### 6.2. Inspecting from the Registry, Not Just Local Cache

If the Docker Buildx plugin is installed and registry read access is permitted:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Output can include:

- `Name` and top-level `Digest`.
- `MediaType` for image index/list or single-platform manifest.
- `Manifests` showing OS, architecture, and digest for each entry.
- Entries representing attestations or metadata rather than runnable platforms.

`docker buildx imagetools inspect` reads metadata **from the registry**; `docker image inspect` reflects **local** image objects. The two tools return different views; always record the source to avoid mismatched comparisons.

### 6.3. Heterogeneous Node Pool Case

Suppose a Deployment runs across two node types:

| Node | Platform | Pinned in Deployment | Selected Artifact |
|---|---|---|---|
| node-a | `linux/amd64` | `api@sha256:<INDEX_DIGEST>` | amd64 manifest in the index |
| node-b | `linux/arm64` | `api@sha256:<INDEX_DIGEST>` | arm64 manifest in the index |

If each platform was built, scanned, and signed/attested properly, index pinning controls the **artifact set**. However, if you only scanned the amd64 child, **you cannot claim** the arm64 child was automatically verified the same way.

## 7. Tags and Digests at the Registry: What Happens on Pull?

### 7.1. Pulling by Tag

Logically, the client:

1. Identifies the registry and repository.
2. Requests resolving the current **tag** to a manifest/index.
3. Fetches metadata and verifies corresponding blob contents.
4. Selects the platform if it is an index.
5. Uses cached blobs or downloads missing layers/config.
6. Starts the container from the resolved image.

If the tag changes between two pulls, the client can receive a **different digest**. Caching, registry mirrors, policies, and pull timing influence which image gets used at a given moment.

### 7.2. Pulling by Digest

With a reference:

```text
docker.io/library/alpine@sha256:<REAL_DIGEST>
```

the client requests the exact object with the specified digest rather than asking what a tag currently points to. If the object still exists, access is authorized, and the runtime supports a matching platform, the client verifies the received object matches the requested digest.

**This does not mean** the pull is guaranteed to succeed: the registry may have deleted blobs, credentials may have expired, network may fail, or no manifest/platform may match.

### 7.3. What Is a Tag Race?

Two pipelines A and B running concurrently:

```mermaid
sequenceDiagram
    participant A as Pipeline A
    participant B as Pipeline B
    participant R as Registry
    participant D as Deployment
    A->>R: Push build A, tag :staging -> D1
    A->>D: Test/approve :staging
    B->>R: Push build B, retag :staging -> D2
    D->>R: Pull :staging on deploy
    R-->>D: Returns D2
    Note over D: Running artifact is not the tested D1
```

A race does not require a hacker; two legitimate pipelines can trigger it. The fix is to **test/scan/promote/deploy by the same recorded digest**. Tags can remain for UX, but must not substitute for the approved artifact's identity.

## 8. What Do Tags Mean in Release Design?

### 8.1. Four Common Tagging Strategies

| Strategy | Example | Pros | Risks |
|---|---|---|---|
| Moving environment tag | `:dev`, `:staging`, `:prod` | Easy to see current environment | Easy to overwrite, races, and inconsistent rollouts |
| Moving branch tag | `:main`, `:develop` | Convenient for continuous testing | Cannot reproduce exact past state from tag alone |
| Version tag | `:v1.8.0` | Easy for humans to look up releases | Still mutable unless registry enforces immutability |
| Build/commit tag | `:build-1042`, `:git-abcdef1` | Ties to build metadata | Only a label; can be misapplied/overwritten |

**Best practice:** use **tags for discovery and human communication**, and **digests to bind tested artifacts**. Where registry-level immutability is needed, enable tag immutability and strict repository permissions while still recording digests.

### 8.2. `latest` Is a Tag, Not an Update Policy

`latest` does not:

- Guarantee the highest semantic version.
- Guarantee the newest CVE patches.
- Guarantee the image was scanned, signed, or approved.
- Automatically upgrade running containers.
- Guarantee every node will re-pull on startup.
- Prevent the publisher from changing the tag's content.

Thus production should use explicit versions and/or digests; to prevent genuine drift, **deploy by digest** and verify artifact provenance.

### 8.3. Can Immutable Tags Replace Digest Pinning?

Registry-enforced immutable tags help ensure **a tag is not reassigned** within the active policy scope. However:

- Scope and exceptions vary by registry/organization.
- Repositories can be migrated or deleted.
- Policies can be altered by administrators.
- A tag name carries no digest in the deployment manifest.
- A deployment specifying only a tag does not itself prove the artifact underwent signature verification.

A stronger design is **tag immutability + digest pinning + signature/provenance verification + audit/retention**.

## 9. Docker CLI: Reading the Right Information

### 9.1. Basic Observation Commands

On an authorized lab Docker Engine, run:

```bash
docker version
docker pull alpine:3.21
docker image ls --digests alpine
docker image inspect alpine:3.21 --format '{{.Id}}'
docker image inspect alpine:3.21 --format '{{json .RepoTags}}'
docker image inspect alpine:3.21 --format '{{json .RepoDigests}}'
```

`docker pull` downloads the image into the local cache, so run it only on **lab machines** and authorized registries. The `inspect` and `image ls` commands are read-only against existing local image metadata.

**Reading output correctly:**

- `.Id`: local image config/content ID.
- `.RepoTags`: local `repository:tag` references pointing to the image.
- `.RepoDigests`: `repository@digest` entries recorded for the local image.
- The `DIGEST` column in `docker image ls --digests`: useful, yet does not replace checking media type/index on the registry.

Do not infer that a tag present in the local image store still points to the same digest at the registry. Only a fresh resolution against the registry gives you the **registry's view at that point in time**.

### 9.2. Checking the Top-Level Digest from the Registry

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

This command reads from the registry and may require the Buildx plugin. Record:

- Query timestamp in UTC.
- Registry/repository/tag.
- Top-level digest and media type.
- Relevant platform manifests.
- Runtime/Buildx version and registry identity.

If the network/registry is unreachable or the plugin is missing, record the limitation; never fabricate a digest from a version name.

### 9.3. How to Use a Real Digest

A lab workflow:

```bash
# Step 1: Docker prints the real digest during pull.
docker pull alpine:3.21

# Step 2: Read the recorded repository digests.
docker image inspect alpine:3.21 --format '{{json .RepoDigests}}'

# Step 3: Pull using the real digest of the appropriate repository/object.
# docker pull docker.io/library/alpine@sha256:<REAL_DIGEST>
```

The last line is **intentionally commented out** because `<REAL_DIGEST>` is only a placeholder. Copy real digest values from verified sources—do not copy example strings and do not blindly substitute `.Id`.

### 9.4. Should You Run `docker pull repo:tag` Repeatedly to Prevent Drift?

Re-pulling a tag **updates the local reference to the registry's state at that moment**, yet does not solve the core problem:

- The tag can still change **after the pull**.
- Different nodes/build pipelines may resolve at different times.
- Yesterday's scan/test results may have applied to an older digest.
- A tag-based rollout can become inconsistent across a cluster.

**Pinning and storing the tested digest** decouples artifact selection from deployment timing.

## 10. Dockerfile `FROM`: Pinning Base Images for the Right Purpose

### 10.1. Tag-Based `FROM` Can Cause Base-Image Drift

A common Dockerfile:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY . .
CMD ["python", "main.py"]
```

Even when source code does not change, the `python:3.13-slim` tag can be updated by the publisher to a newer base image. When rebuilt and resolved against the new base, outputs can change in:

- Package versions inside the base image.
- Image metadata/config.
- System libraries and vulnerability status.
- Layer digests.
- Final image manifest digest and image ID.

Having base tags updated to patch bugs **is generally good**, yet if builds/releases do not record it, testing and traceability cease to be repeatable.

### 10.2. Pinning the Base by Digest

Structural example:

```dockerfile
# DIGEST_PLACEHOLDER: replace with a real, verified digest.
FROM python:3.13-slim@sha256:<REAL_BASE_IMAGE_DIGEST>

WORKDIR /app
COPY --chown=10001:10001 . .
USER 10001:10001
CMD ["python", "main.py"]
```

This example is not runnable due to the placeholder. In supported Dockerfiles, when specifying `tag@digest`, **the digest binds the content**; the tag aids human readers in seeing the base image stream. This does not mean "always get new Python patches": rather, pinning **holds the chosen artifact constant** until the digest is updated in source/deployment.

This is essential for reproducibility of the base dependency, while also requiring a controlled digest-update workflow so CVEs do not accumulate.

### 10.3. Multi-Stage Builds Must Check All Image Sources Too

```dockerfile
# Structural illustration only; replace placeholders with real digests.
FROM golang:1.24@sha256:<BUILDER_DIGEST> AS builder
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21@sha256:<RUNTIME_DIGEST>
COPY --from=builder /out/server /usr/local/bin/server
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
```

In real pipelines, examine all of:

- **Builder stage base**: build toolchain code is also a supply-chain dependency.
- **Runtime stage base**: OS/libraries executing the service.
- **`COPY --from=<external image>`** if used: also an image dependency requiring control.
- Packages installed via `RUN`: a Dockerfile with a pinned `FROM` that still fetches mutable dependency versions is **not yet fully reproducible**.
- Network/time/build args/toolchains: can also alter outputs.

Never claim a "Dockerfile is 100% reproducible" just because of a `FROM ...@sha256` line.

### 10.4. Pinning Digests vs. Updating Security Patches

An anti-pattern:

1. A team pins the base image at digest D1.
2. The publisher fixes a CVE in the base and pushes digest D2.
3. The team never updates the Dockerfile because "digests must stay immutable."
4. The app keeps building/running on D1 with a known patched CVE.

**Solution:** keep **an immutable identifier per release** while running a **controlled update workflow**:

```mermaid
flowchart LR
    NEW["Base update / CVE advisory"] --> PR["PR updating base digest"]
    PR --> BUILD["Rebuild application image"]
    BUILD --> TEST["Functional tests + security scans"]
    TEST --> SIGN["Sign / attest release digest"]
    SIGN --> DEPLOY["Promote new digest"]
    DEPLOY --> AUDIT["Record release, monitor, and rollback"]
```

Digest pinning solves **stability when deploying a specific release**; update automation solves **freshness and remediation**. You need both.

## 11. Build Reproducibility: A Digest Does Not Record Every Cause

### 11.1. Same Source Does Not Guarantee the Same Image Digest

Two builds from the same Git commit can differ because:

- A base tag moved.
- Registry dependencies or package versions changed.
- Timestamps, file metadata, build args, labels, or toolchain outputs changed.
- BuildKit/frontend/build tool versions differed.
- Platform `amd64` vs. `arm64` or compiler flags differed.
- Artifact compression/manifest serialization differed.
- Build secrets, proxies, caches, or network inputs differed.

Therefore, if two builds yield different digests, investigate **why artifact bytes changed**. Do not automatically assume an attack.

### 11.2. Reproducible Builds, Content Digests, and Signed Provenance Differ

| Concept | Desired Guarantee | Additional Verification Needed |
|---|---|---|
| Digest pinning | Referenced artifact has identical content identifier | Is it the right registry/object/platform and still available? |
| Reproducible build | Deterministic inputs and process yield identical outputs | Toolchain, timestamps, build environment, dependencies |
| Source provenance | Artifact produced by a specific source/build workflow | Attestation, signer identity, trust policy |
| Vulnerability scan | Detects known vulnerabilities within scanner scope at scan time | Scanner DB, platform, SBOM coverage, false positives |
| Signature verification | Artifact/attestation signed by a trusted identity | Key/identity/issuer policy, revocation, and artifact digest |
| Registry immutability | Registry restricts renaming tags/artifacts per policy | Scope, admin permissions, retention, and audit |
| Runtime hardening | Workload is constrained at execution time | User, capabilities, seccomp, secrets, network, host kernel |

Each layer answers a different question. Signing a malicious digest with a compromised key does not make the application safe; you must protect and verify the signer's identity itself.

## 12. Kubernetes: Tags, Digests, and imagePullPolicy

### 12.1. Deploying by Tag

Abbreviated Pod spec example:

```yaml
containers:
  - name: api
    image: registry.example.invalid/team/api:v1.8.0
    imagePullPolicy: IfNotPresent
```

This is an **illustrative snippet**, not a complete Pod. `IfNotPresent` tells kubelet/container runtime to pull only if the image is absent locally per applicable policy. If that tag already exists on a node, startup may use the stale cached image while another node resolves the new tag.

Thus a Deployment with the same `image: repo:tag` can inadvertently run different artifacts if the tag changes and pulls/caches differ.

### 12.2. Three Values of imagePullPolicy

| Policy | When Kubelet Starts a Container | Locks Image Content? |
|---|---|---|
| **`Always`** | Every startup, kubelet asks runtime to pull/resolve reference against registry; cached blobs may be reused | **No** if using a mutable tag |
| **`IfNotPresent`** | Pulls when image is missing locally | **No** if using a mutable tag; node caches can differ |
| **`Never`** | Does not fetch image; runs only if local image satisfies reference | **No**; depends on preloaded content |

`Always` does not force re-downloading every layer: the runtime can verify and reuse cached blobs matching the digest. More importantly, **`Always` does not make a tag immutable**. It can cause different startups to resolve to different digests if the tag changed.

### 12.3. Default Values You Must Understand Correctly

When a Pod object is **initially created** and `imagePullPolicy` is omitted, Kubernetes sets a default depending on reference form:

- No tag or `:latest` → typically `Always`.
- Non-`latest` tag → typically `IfNotPresent`.
- Digest-based image reference → typically `IfNotPresent`.

Kubernetes documents that **the default field is populated when the object is initially created and does not automatically update merely because the tag/image reference later changes**. When reviewing an existing workload, read the **actual Pod spec**, never inferring pull policy solely from the current image string.

### 12.4. Deploying by Digest

A reference Deployment for a least-privilege Linux workload:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/team/api@sha256:<RELEASE_DIGEST>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
```

**Deployment notes:**

- `<RELEASE_DIGEST>` must be replaced with a **real digest**. This manifest is a template; do not apply directly.
- Namespace `payments` must exist; image registry and pull credentials must be properly provisioned.
- Read-only root filesystem may require temporary volumes appropriate for the app.
- SecurityContext mitigates some runtime risks, **not replacing** provenance/digest verification.
- The image digest may be an index for a multi-platform node pool; scan the relevant child manifests.
- `IfNotPresent` with a digest still pins the exact requested object when cached; it does not mean any arbitrary local image with a similar tag will be used.

### 12.5. Why Pinning Does Not Automatically Restart Running Pods

If a registry tag moves or a new CVE is disclosed:

- **Already running Pods** do not automatically rebuild or roll out on registry changes.
- With a digest-pinned Deployment, changing releases requires **updating the PodTemplate image digest** or another intentional change.
- Kubernetes controllers create new Pods matching the desired spec; verify node compatibility and rollout status.
- **`imagePullPolicy: Always`** is not an auto-update mechanism for already running containers.

Update workflows must combine GitOps/CI changes, rollout strategies, health checks, and rollback.

## 13. Consistency Across Nodes: Don't Compare Image Tags Alone

### 13.1. Scenario: Nodes A and B Running Different Images

Assume:

1. Node A previously pulled `api:prod` when the tag pointed to D1.
2. Registry tag `api:prod` moved to D2.
3. Node B did not have the image cached.
4. The Deployment scales out a Pod with `imagePullPolicy: IfNotPresent`.

What can happen:

| Pod | Node | Image Reference in Spec | Actual Image Artifact |
|---|---|---|---|
| api-1 | Node A | `api:prod` | Cached D1 |
| api-2 | Node B | `api:prod` | Newly pulled D2 |

Both Pods show the same **tag string**, yet artifacts differ. Schema/config compatibility bugs between the two versions can be misdiagnosed as network glitches or data races.

### 13.2. Reconciling by Content Identity

In Kubernetes, you can observe:

```bash
kubectl get pod -n payments -l app=api \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,IMAGE:.spec.containers[0].image,IMAGEID:.status.containerStatuses[0].imageID'
```

This assumes the target container is index 0; if a Pod has multiple containers/init containers, select by container name during analysis. `imageID` reflects runtime-reported info; **its syntax can vary** across containerd/CRI-O/runtimes and may reference a digest or runtime identifier. Cross-check against released artifacts and platforms; do not assume `imageID` always equals the top-level registry **index digest**.

### 13.3. Better Rollout Rules

- Release manifests are generated from **tested digests**.
- Replicas in the same Deployment receive the **same pinned top-level reference**.
- Run health/integration tests on the **platforms** actually deployed.
- Store release records containing the index digest and platform manifest digests.
- Monitor runtime `imageID`/resolved identity to detect drift or policy bypass.
- To roll back, select a prior release digest that is still retained and approved.

## 14. CI/CD: Capturing the Digest at the Right Time

### 14.1. Pipelines Prone to Races When Passing Only Tags

Weak design:

```text
CI Build -> push :staging
CI Test  -> test :staging
Security -> scan :staging
Deploy   -> deploy :staging
```

Each step resolves the tag at a different time. If concurrent pipelines overwrite the tag, steps can operate on **different artifacts** under the same name.

### 14.2. Pipeline Using Digest as Release Identity

```mermaid
flowchart LR
    SRC["Reviewed source commit"] --> BUILD["Build + push image"]
    BUILD --> DG["Capture top-level digest from push output"]
    DG --> TEST["Test exact digest"]
    DG --> SCAN["Scan/SBOM exact digest and platforms"]
    TEST --> GATE["Security/quality gate"]
    SCAN --> GATE
    GATE --> SIG["Sign/attest and verify identity policy"]
    SIG --> PROM["Promote exact digest"]
    PROM --> DEP["Deploy image@sha256"]
    DEP --> OBS["Record + runtime verification"]
```

The digest is passed across steps as **build artifact metadata**, rather than resolving a tag ad hoc. When producing multi-platform images, record whether the digest is an **index** or child manifest and verify all platforms within deployment scope.

### 14.3. Docker Buildx Supports Exporting Metadata

Pipeline **descriptive example** (do not run automatically; hostnames and image names are fictitious):

```bash
# Example for a CI runner authorized to build/push to the registry.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/team/api:build-1042 \
  --push \
  --metadata-file build-metadata.json \
  .

# Read metadata field if supported by the Buildx version.
jq -r '."containerimage.digest"' build-metadata.json
```

`--metadata-file` creates a **metadata file in the CI job workspace**, not inside image content; manage it under artifact retention policy and never store raw secrets in it. Output digest fields and metadata schemas must be verified against the Docker Buildx version.

**Critical rule:** do not obtain the digest from a later `docker pull repo:tag` after another pipeline may have altered the tag. Ideally, capture the exact digest confirmed by the build/push job and re-verify against the registry in the release environment.

### 14.4. What Should a Release Record Contain?

```yaml
release:
  service: payments-api
  source_commit: "<FULL_GIT_COMMIT>"
  build_run: "ci-1042"
  image_repository: "registry.example.invalid/team/api"
  image_digest: "sha256:<REAL_TOP_LEVEL_DIGEST>"
  image_media_type: "application/vnd.oci.image.index.v1+json"
  platforms:
    - linux/amd64
    - linux/arm64
  sbom_reference: "<SBOM_ARTIFACT_REF>"
  vulnerability_scan_reference: "<SCAN_REPORT_REF>"
  provenance_reference: "<ATTESTATION_REF>"
  approval_reference: "<CHANGE_OR_RELEASE_ID>"
  deployed_at_utc: "<TIMESTAMP>"
```

This is a **documentation template**; placeholders must be replaced with real data. Each reference should point to an auditable record with access control and retention—never copy tokens or private keys into the file.

## 15. How Do Pinning and Verifying Differ?

### 15.1. Three Independent Security Questions

1. **Integrity:** does the artifact have the exact bytes/digest selected?
2. **Authenticity/provenance:** was the artifact built/published by a **trusted identity and pipeline**?
3. **Security posture:** has the artifact been scanned and checked, and what CVE/policy risks apply **right now**?

Digest pinning strongly answers question (1). Signatures with trust policies, attestations, and CI/registry protection address question (2). Scanning, SBOMs, policies, runtime hardening, and patching address question (3).

### 15.2. A Digest Is Not a Digital Signature

An attacker can build a malicious image and know its exact SHA-256 digest. Knowing the digest does not establish who created it. If a deployment takes that digest from an untrusted source, it stably pins a malicious image.

When using signing tools like Sigstore/Cosign or another signing system:

- Verify the signature/attestation **bound to the exact image digest**.
- Verify **identity/signer/issuer or key** per trust policy.
- Verify build provenance/commit/workflow where required.
- Manage private signing keys or keyless identity workflows properly.
- Prevent bypasses: all deployment paths must pass through admission/verification policy.
- Test failure modes when signatures are missing, have the wrong identity, or mismatch the digest.

Do not stop at "signature valid" without knowing **who is authorized to sign production artifacts**.

### 15.3. Nor Is a Digest a Vulnerability Scan Result

A scanner report such as:

```text
Repository:   registry.example.invalid/team/api
Digest:       sha256:<D1>
Platform:     linux/amd64
Scanned at:   <UTC timestamp>
DB version:   <vulnerability database version>
Findings:     <severity and packages>
```

...speaks only to that **artifact/platform and scan timestamp**. If the registry tag moves to D2 while the deployment still specifies the tag, D1's scan result **does not prove** D2 was checked.

Furthermore, a new CVE can be disclosed after D1's scan. D1's digest stays the same, yet triage must be updated. Therefore **continuous vulnerability management** is required, not scanning once and pinning indefinitely.

### 15.4. SBOMs Must Bind to the Exact Object/Platform

An image index can contain:

- An amd64 manifest with packages/binaries A.
- An arm64 manifest with packages/binaries B.
- Additional attestation/referrer metadata.

An SBOM generated from the amd64 child does not automatically cover arm64. Reports must state the **SBOM target digest/platform** and policy coverage. If platform artifacts are built independently, verify dependencies and signatures for each applicable scope.

## 16. Registry Security: Tag Immutability, Permissions, and Retention

### 16.1. Necessary Controls

| Registry Control | Purpose | What It Cannot Replace |
|---|---|---|
| Restricted push/tag permissions | Only approved publishers can modify tags/artifacts | Signature/provenance verification |
| Immutable tag rules | Prevent retagging within policy scope | Digest pinning and CVE remediation |
| Push/tag/delete auditing | Identify actors and registry changes | Endpoint security if logs are missing |
| Retention/garbage collection | Preserve artifacts needed for rollback and audit | Artifact integrity |
| Vulnerability scanning | Detect CVEs per database/policy | Publisher authenticity |
| Signature/attestation storage | Store provenance evidence | Signer verification at deploy |
| Registry replication/mirroring | Increase availability, support promotion | Identical digests if transforms occur |
| MFA/service account and short-lived tokens | Reduce privilege and credential risk | Pod/host runtime controls |

### 16.2. Digests Are Immutable, Yet Artifacts Can Disappear

Deleting or moving a tag does not change D1's bytes. However, registry retention/garbage collection can remove manifests/layers no longer retained by policy.

Consequences:

- `docker pull repo@sha256:D1` fails.
- New clusters cannot spin up the old release.
- Disaster recovery/rollback lacks needed artifacts.
- Signatures/SBOMs/attestations may be lost or inaccessible if stored out of sync.

Ensure **release digests and related blobs are retained long enough**, or maintain reliable backups/artifact storage for recovery.

### 16.3. Copying/Mirroring/Promoting Images Can Change Digests

If a copy tool preserves object bytes and media types unchanged, the corresponding digest can remain identical. If copying **converts manifest media types, recompresses layers, alters index descriptors, or edits metadata**, object bytes change and digests may differ.

Never assume "copying from registry A to B always changes the digest," nor "new image name always keeps the same digest." When promoting across registries:

1. Record the approved source digest.
2. Copy using content-preserving tools where appropriate.
3. Observe the destination digest/manifest/index.
4. Reconcile platform descriptors and required contents.
5. Verify signatures/provenance/attestations at the destination per trust policy.
6. Update release references to **destination registry + verified digest** if the digest changed.
7. Record source→destination mappings in the release record.

Merely sharing the same `:prod` tag name across two registries **does not prove** identical content.

## 17. GitOps, Helm, and Admission: Who Decides the Final Image?

### 17.1. Which Reference Does GitOps Store?

A deployment repository might store:

```yaml
image:
  repository: registry.example.invalid/team/api
  digest: "sha256:<REAL_RELEASE_DIGEST>"
  tag: "v1.8.0"
```

These are **sample values**, not a universal Helm template. Charts support digests differently; inspect rendered manifests and avoid situations where `digest` is set in values yet the template still renders `repository:tag`.

**Review question:** Git holds the digest, but does the **final PodTemplate image** after Helm/Kustomize/admission still carry `@sha256`? If not, digest pinning is not actually enforced.

### 17.2. What Can Admission Policies Do?

A policy layer in Kubernetes or registry integration can:

- Reject images lacking digest-pinned references.
- Permit only approved registries/repositories.
- Verify signatures/attestations and signer identities.
- Bind image digests to a list of approved releases.
- Require compliant SBOM/scan results, per policy/infrastructure.
- Emit audit events for non-compliant images.

Admission controllers may exist that **mutate image tags into digests**. Evaluate **when** they resolve tags, under which registry/credentials, which digest gets recorded, whether race/replay risks exist, and how fail-closed behavior is enforced.

### 17.3. Inspecting Manifests After Controller Processing

If granted read access to a lab Kubernetes namespace:

```bash
kubectl get deployment api -n payments \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

kubectl get pods -n payments -l app=api -o wide
```

For different namespaces or app names, substitute authorized resources. These commands are read-only on specs; **never** run `kubectl set image` in production during exercises unless authorized.

### 17.4. When Building Multi-Platform Images

Pinning the top-level index digest is one step; scanning/signing policies must also cover:

- Index digest.
- Child manifests for deployed architectures.
- Provenance of per-platform build jobs.
- Disallowed platforms in the cluster if policy requires.
- Retention of the index plus all child manifests/blobs.

Do not overlook architecture-specific vulnerabilities or differing dependencies in multi-stage/multi-platform builds.

## 18. Rollback, Incident Response, and Reproducibility

### 18.1. True Rollback Means Reselecting an Approved Artifact

A tag-based rollback:

```text
Revert image tag from :v1.9.0 to :v1.8.0
```

...is reliable only if `v1.8.0` still points to the prior artifact, the registry retained the object, and the runtime resolves/pulls properly.

A digest-based rollback is explicit:

```text
Current release → registry/repo@sha256:<D2>
Rollback        → registry/repo@sha256:<D1>
```

Ensure D1 still exists, platforms match, config/DB schemas are backward-compatible, and the old release can **start safely**, not just pull.

### 18.2. If a Registry Tag Is Unauthorizedly Modified

Proper investigation sequence:

1. Identify which tag, repository, registry, and timestamp changed.
2. Collect registry audit history: pushes, tags, deletes, credentials, and principals.
3. Record pre-change D1 and post-change D2 from trusted logs/evidence.
4. Check which deployments referenced the **tag** and may have pulled D2.
5. Check which deployments pinned D1, plus runtime `imageID` and node/platform state.
6. Check whether CI, signing keys, or registry/service-account permissions were abused.
7. Isolate/revoke compromised credentials per IR runbook.
8. Restore artifacts/retention from trusted sources and redeploy verified digests.
9. Update tag-mutation alerts, policies, and release promotion rules.

**Never** just reset `:prod` back to D1 and assume every Pod reverted to D1: verify rollouts, Pod caches/pull policies, and runtime identities.

### 18.3. Three Independent Properties: Identity, Availability, Security

```mermaid
flowchart TD
    D["Pinned digest"] --> I["Identity/Integrity: exact object"]
    R["Registry retention + backups"] --> A["Availability: pullable/recoverable"]
    V["Signing + provenance + scanning + policy"] --> S["Security/Trust: approved and updated"]
    I --> READY["Release eligible for production"]
    A --> READY
    S --> READY
    READY --> RUN["Runtime hardening, monitoring, and incident response"]
```

This is a control model, not proof an artifact is "unexploitable." When recovery is required, **identity, availability, and trust** must all be verified.

## 19. DevSecOps Scenarios to Analyze

### 19.1. Case A — Tag `prod` Overwritten Mid-Deployment

**Context:** pipeline A scans D1, pipeline B reassigns `:prod` to D2, GitOps only holds the tag.

**Problem:** new Pods can receive D2 rather than the tested D1. "Scan passed" CI logs do not prove what ran.

**Redesign:** capture digest D1 at build/push, scan/sign/test/promote D1, reference `@sha256:D1` in GitOps, restrict retag permissions, and monitor runtime digests.

### 19.2. Case B — Version Tag Republished to Patch a CVE

**Context:** publisher updates base image under tag `3.21` to add a patch. Dockerfile uses `FROM alpine:3.21`.

**Problem:** new builds pick up the new base; good for patching, yet changes outputs under the same "version tag." If releases do not record base digests, reproducing or proving which base was tested is hard.

**Redesign:** pin base digests per release, automate PRs updating digests when upstream patches, and run tests/scans before approval.

### 19.3. Case C — One Index, Two Platforms

**Context:** team pins index I for AMD64 and ARM64 yet tests binaries only on AMD64.

**Problem:** I locks descriptor lists; it **does not turn ARM64 binaries into AMD64 binaries**. ARM64 may have different dependencies.

**Redesign:** scan/attest/test both child manifests, store platform digest mappings, and verify node pool platform scheduling.

### 19.4. Case D — Registry Retention Deletes Old Release

**Context:** product pins digest D1 and preserves YAML, yet registry garbage collection deletes the image after a period.

**Problem:** digest identity is unchanged, yet pulls and rollbacks fail because the object is gone.

**Redesign:** retain artifacts/child blobs/attestations per lifecycle, configure valid backup/replication, test restores, and document retention SLAs.

### 19.5. Case E — Image Copied to Internal Registry

**Context:** upstream registry image has digest D1; mirroring tool converts manifest format into internal registry, generating D2.

**Problem:** the copy may be functionally equivalent yet have a different digest; replacing D1 with D2 cannot be assumed safe merely because tags match.

**Redesign:** inspect source/destination manifests, signer/provenance, platform child digests, and record approved mappings.

### 19.6. Case F — Artifact Has Exact Digest Yet Untrusted Signer

**Context:** attacker supplies digest of an attacker-pushed image; pipeline lacks verification and only checks "contains `@sha256`."

**Problem:** immutable reference to the **exact malicious image**. Integrity to an arbitrary hash does not equal trusted origin.

**Redesign:** registry allowlist, source/build provenance verification, signer identity policy, restricted CI credentials, and security gates.

## 20. Lab Exercise 1 — Reading Tags, Digests, and Docker Image IDs

### 20.1. Objective and Safety Conditions

This lab distinguishes **tag-based image references**, **registry digests**, and **local image config IDs**. Requires Docker CLI and a lab Engine permitted to pull public images; no Docker socket mounts into containers, no daemon/registry modifications, and no artifact pushes.

If pull rights are unavailable or you are connected to a production Docker context, read command structures and analyze sample output only; **never switch Docker contexts or escalate host privileges just to force the lab to run**.

### 20.2. Step 1 — Identify the Connected Engine

```bash
docker context show
docker version
```

Record client/server versions and daemon host. If Docker CLI connects to a remote Engine via SSH, pulls change the image cache **on the Engine server**, not necessarily on the workstation.

### 20.3. Step 2 — Pull an Explicit Tag

```bash
docker pull docker.io/library/alpine:3.21
```

Read the `Digest: sha256:...` line displayed by Docker. Do not copy digests from old docs as real values; publishers update tags.

### 20.4. Step 3 — Inspect Local Metadata

```bash
docker image ls --digests alpine

docker image inspect docker.io/library/alpine:3.21 \
  --format 'ImageID={{.Id}}'

docker image inspect docker.io/library/alpine:3.21 \
  --format 'RepoTags={{json .RepoTags}}'

docker image inspect docker.io/library/alpine:3.21 \
  --format 'RepoDigests={{json .RepoDigests}}'
```

**Report template:**

| Field | Actual Value Filled by Learner | What It Represents |
|---|---|---|
| Repository:tag | ... | Reference name whose mapping can change at the registry |
| Digest from `docker pull` | ... | Object digest reported by registry/runtime |
| `ImageID` | ... | Image config-based ID of the local image |
| `RepoDigests` | ... | Registry/repository references and digests stored in local metadata |
| Time UTC | ... | Observation timestamp |
| Engine version/platform | ... | Contextualizes results |

**Question:** if `ImageID` and repository digest differ, is that proof the image was tampered with? **No.** The two fields can represent different objects; identify object types before comparing.

### 20.5. Pass Criteria

Learners can explain: "Tags select an image at resolution time; digests identify a manifest/index by bytes; Docker Image ID typically comes from image configuration and must not be arbitrarily used as a registry manifest digest."

## 21. Lab Exercise 2 — Simulating Mutable Tags Locally on the Lab Machine

### 21.1. Idea

`docker tag` creates/assigns a **local `name:tag` reference** to an existing image. It **does not push** tags to a registry. We will point one local tag `lesson-tag-demo:current` sequentially at two different images to simulate "same name, changed content" inside the local image store.

**Safety scope:** use the lab Docker Engine only, creating a new demo tag. First check the tag is unused so you do not overwrite anyone else's local reference. Never use `:prod` or real application repositories.

### 21.2. Verify the Demo Name Does Not Exist Yet

```bash
docker image inspect lesson-tag-demo:current --format '{{.Id}}'
```

If Docker reports image not found, the demo name is undefined in the observed local store. If a result appears, **pick a different demo name**—do not overwrite it.

### 21.3. Assign the Local Tag to Image A

```bash
docker pull alpine:3.21
docker tag alpine:3.21 lesson-tag-demo:current

docker image inspect lesson-tag-demo:current \
  --format '{{.Id}}'
```

Record the Image ID as **A-ID**.

### 21.4. Point the Same Local Tag to Image B

```bash
docker pull busybox:1.36
docker tag busybox:1.36 lesson-tag-demo:current

docker image inspect lesson-tag-demo:current \
  --format '{{.Id}}'
```

Record the Image ID as **B-ID**. In a typical lab, A-ID differs from B-ID because the images differ; otherwise inspect engine/context/image state before concluding.

### 21.5. What Just Happened

- The tag text `lesson-tag-demo:current` stayed identical.
- The local mapping from tag to image switched from Alpine to BusyBox.
- Alpine's earlier content ID **was not altered**.
- This is a **local name re-assignment simulation**, not proof a registry tag changed.
- A deployment pulling a registry tag depends on registry resolution, not local demo tags on another engine.

### 21.6. Clean Up Only the Demo Local Tag

```bash
docker image rm lesson-tag-demo:current
```

This command removes only the created demo tag name. Do not run `docker system prune` and do not delete images by raw ID, as those images may be used in other labs.

**Summary question:** if CI scanned A yet deployment relies solely on the same tag now pointed by the registry to B, is A's scan result sufficient safety evidence for B? **No.**

## 22. Lab Exercise 3 — Multi-Platform Indexes and Platform Manifests

### 22.1. Prerequisites

Docker CLI with Buildx plugin and **public registry read** access. The command below neither pushes nor deletes images. If Buildx is unavailable, analyze OCI structure from Sections 5–6 and do not fabricate output.

### 22.2. Query the Top-Level Artifact

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Locate:

1. `MediaType` of the top-level object: manifest vs. manifest list/index.
2. Top-level `Digest`.
3. `Manifests` list (if present).
4. Both `linux/amd64` and `linux/arm64` entries if currently provided by the image.
5. Digest of each platform manifest.
6. Any non-runnable platform entries displayed.

### 22.3. Analysis Template

| Artifact | Media type / platform | Actual Digest Retrieved | Meaning |
|---|---|---|---|
| Top-level | Index or single manifest | ... | First object the image reference points to |
| Child A | `linux/amd64` | ... | Manifest for x86-64 |
| Child B | `linux/arm64` | ... | Manifest for ARM64 |
| Additional metadata | Attestation/unknown (if any) | ... | Not automatically a runtime platform |

### 22.4. Questions

- Do two nodes of different architectures pinning the same top-level index digest necessarily run identical binary bytes?
- If a scanner checks only the amd64 child, can it confirm all arm64 children are CVE-clean?
- Why can local Docker `.Id` differ from the top-level registry index digest?
- If CI records only the amd64 child digest yet the cluster has arm64 nodes, how should the release design change?

**Pass criteria:** draw index → child manifests → config/layers and distinguish digests by exact object.

## 23. Lab Exercise 4 — Reviewing a Dockerfile with an Unpinned Base Image

### 23.1. Prompt

A team is using:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
USER node
CMD ["node", "server.js"]
```

Suppose Git source and lockfile stayed identical yet the base tag was updated by the publisher. The team wants to know why the new build output digest differs from the prior release.

### 23.2. Learner Tasks

1. Identify the unpinned **base reference**.
2. State three causes that can change output despite unchanged source.
3. Propose a `FROM ...@sha256:<DIGEST>` form.
4. Explain why npm dependencies/package registry, lockfile, and toolchain still need protection.
5. Propose a digest update workflow incorporating security scans, tests, and review.
6. Distinguish the **base image** digest from the **final application image** digest.

### 23.3. Suggested Solution

Structural fix example:

```dockerfile
# Do not run literally: replace with real digest of an approved base.
FROM node:22-alpine@sha256:<BASE_DIGEST>
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
USER node
CMD ["node", "server.js"]
```

- Pinning `FROM` binds the base artifact by digest.
- `npm ci` uses lockfiles and integrity metadata where available, yet package registry, build environment, scripts, and other nondeterministic factors must be considered.
- A base image updated for patches requires a PR bumping the digest, rebuilding the final image, testing/scanning/signing, and recording the **final image digest**.
- Never deploy `node:22-alpine` from a public registry merely because it has the same `22` text.

**What not to do:** use dummy example digests as release values and blame pull failures on "Docker being broken."

## 24. Lab Exercise 5 — Analyzing Kubernetes imagePullPolicy

### 24.1. Three Configurations to Compare

**Pattern A: mutable tag, local cache**

```yaml
containers:
  - name: api
    image: registry.example.invalid/team/api:prod
    imagePullPolicy: IfNotPresent
```

**Pattern B: mutable tag, resolved on every start**

```yaml
containers:
  - name: api
    image: registry.example.invalid/team/api:prod
    imagePullPolicy: Always
```

**Pattern C: digest-pinned**

```yaml
containers:
  - name: api
    image: registry.example.invalid/team/api@sha256:<RELEASE_DIGEST>
    imagePullPolicy: IfNotPresent
```

All are sample Pod spec snippets; do not deploy directly.

### 24.2. Timing Problem

Suppose `:prod` points to D1 on Monday and D2 on Friday. Node A cached D1; Node B does not have the image.

| Pattern | What Can Happen | Conclusion |
|---|---|---|
| A | Node A uses cached D1, Node B pulls D2 | Same tag, different Pod artifacts |
| B | On start, runtime resolves current tag then uses cached blobs matching digest; may switch to D2 | Does not pin content, just increases resolution frequency |
| C | Runtime requests exact D1 if selected release digest is D1 | Immune to tag drift switching artifacts, yet D1 must still exist |

**Key question:** does Pattern B cause **currently running Pods** to auto-restart after the tag changes? **No.** `Always` affects launch/pull time, not an auto-detect/push-upgrade system for running processes.

### 24.3. Read-Only Check on an Authorized Lab Cluster

```bash
kubectl get deployment api -n payments \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

kubectl get pods -n payments -l app=api \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,IMAGE:.spec.containers[0].image,IMAGEID:.status.containerStatuses[0].imageID'
```

Not every cluster has namespace `payments` or Deployment `api`. Use only in labs with those resources, or adapt names within authorized scope.

Record differences between **spec image** and **runtime `imageID`**, noting caveats on container runtime formats and multi-platform manifests. Never delete/rollout Pods just to test cache behavior in production.

## 25. Lab Exercise 6 — Building a Digest-Based Release Gate

### 25.1. Scenario

The `payments-api` pipeline has three concurrent jobs:

- Job A builds artifact D1 and produces a PASS scan report for D1.
- Job B pushes artifact D2 and moves tag `:staging`.
- Job C deploys a manifest specifying `image: payments-api:staging`.

No attacker is present; this is an **operational race condition** flaw. You must fix the design, not just add sleeps or retries.

### 25.2. Release Gate Requirements Table

| Gate | Immutable Input to Match | What Must Be Blocked |
|---|---|---|
| Build/push | Source commit + build metadata + produced digest | Release lacking an explicit digest |
| Functional test | Exact digest to be deployed | Testing D1 yet deploying D2 |
| Scan | Digest, media type, and all applicable platforms | Scan report for a different artifact |
| SBOM | SBOM target digest/platform | SBOM of base or a different child |
| Sign/provenance | Attestation bound to digest + trusted identity | Signature from wrong signer/workflow |
| Registry promotion | Source→destination digest mapping | Unreviewed byte changes |
| GitOps/admission | Final PodTemplate image `@sha256` | Mutable tag alone |
| Rollout | Runtime-resolved image identity and health | Pod differs from release or fails readiness |
| Retention/rollback | D1 and required blobs/attestations still present | No artifact available to recover |

### 25.3. Policy Pseudocode (Illustrative, Non-Runnable)

```text
require release.image_repository in approved_registries
require release.image_digest != ""
require is_valid_sha256_digest(release.image_digest)
require scan.target_digest == release.image_digest
require tests.target_digest == release.image_digest
require verify_signature(release.image_digest, trusted_identity_policy)
require verify_provenance(release.image_digest, approved_builder_policy)
require coverage_for_all_deploy_platforms(release.image_digest)
require render_deployment_image_by_digest(release.image_repository, release.image_digest)
require retention_policy_keeps_release(release.image_digest)
```

This is **academic pseudocode**. Real systems must handle index/child digest mapping and attestation types per OCI specifications rather than naively matching a single string field across all scanners.

### 25.4. Evaluation Questions

1. Why is checking `release.image_digest != ""` insufficient to prove safety?
2. If the scanner reports PASS for D1, what should the pipeline do when release metadata changes to D2?
3. If the image is multi-platform, what evidence is needed for ARM64?
4. If the destination registry alters manifest bytes during copy, which digests must be stored?
5. When rolling back, is keeping old YAML alone sufficient?
6. Why must signature verification enforce an identity policy rather than merely cryptographic validity?

**Pass criteria:** design connects artifact identity across **every step**, rejects mismatched evidence, and defines clear rollback/retention.

## 26. Project Rules to Apply

### 26.1. For Developers

- Use meaningful tags to describe releases/builds without assuming immutability.
- Record **base image** digests used when building releases.
- Avoid `FROM :latest` or unpinned dependencies when repeatability matters.
- Never embed credentials in image layers, Dockerfiles, or logs.
- Collaborate on bumping base digests on advisories and running regression tests.
- Understand that identical code/tags with differing build digests can stem from differing inputs/metadata.

### 26.2. For CI/CD

- Capture image digests directly from trusted build/push outputs and persist as release metadata.
- Test, scan, SBOM, and attest the **exact digest/platforms**.
- Control push/tag permissions; separate signer and deployer identities.
- Never use mutable tags as the sole key linking pipeline jobs.
- When promoting across registries, verify content integrity and record digest mappings.
- Always maintain a rollback path to an available, approved artifact.

### 26.3. For Platform/Kubernetes

- Render workload images as `repository@sha256:...`.
- Verify actual admitted PodTemplates and runtime identities.
- Manage `imagePullPolicy` intentionally; never confuse `Always` with content pinning.
- Evaluate index/child manifests and differing architectures.
- Enable admission/registry allowlists and signature/provenance verification per risk policy.
- Monitor registry retention, image pull errors, and drift across rollout Pods.
- Never drop least privilege, seccomp, capabilities/LSM, or network policies just because a digest is pinned.

### 26.4. For Security/Incident Response

- Reconcile CVE/SBOM/signature reports by digest and platform.
- On tag retagging, identify who made the change and which Pods actually resolved the new digest.
- Never treat a tag name as proof of which artifact ran.
- Retain build/push/promotion logs, signer identities, image digests, and runtime `imageID`s with timestamps.
- Investigate registry credentials, CI/build integrity, secrets, and host runtimes during compromises.

## 27. Common Misconceptions

| Incorrect or Incomplete Claim | Accurate Interpretation |
|---|---|
| "Tag `latest` is always the newest and best." | It is an ordinary tag whose mapping is managed by the publisher. |
| "Tag `v1.8.0` is immutable by default." | Immutable only if enforced by registry/policy. |
| "Having SHA-256 in the tag name means content is pinned." | A tag string containing hash characters can still change; use `@sha256:...`. |
| "Tags and digests differ only in syntax." | Tags are names; digests identify object bytes. |
| "All `sha256:` values on an image are equivalent." | Manifest/index/config/layer digests refer to different objects. |
| "Docker Image ID is the registry index digest." | Image ID is usually the config digest; registry references use top-level manifest/index digests. |
| "Same digest = identical machine code across all architectures." | An index digest can point to different per-platform child manifests. |
| "Pinning a digest auto-updates the base when CVEs appear." | No; digests must be proactively bumped via release processes. |
| "Having a digest tells you who signed the image." | No; requires signature/provenance verification and identity policy. |
| "Having a digest means zero CVEs." | No; CVE status changes over time and by scanner scope. |
| "An amd64 SBOM covers arm64." | Not automatically; explicit platform coverage is required. |
| "`imagePullPolicy: Always` locks a tag." | It re-resolves the tag on each launch; the tag remains mutable. |
| "`IfNotPresent` across nodes with the same tag always runs the same image." | Stale/fresh caches can yield different artifacts. |
| "Changing a registry tag updates running Pods automatically." | No; requires rollout/recreation per controller and policy. |
| "Keeping a digest in Git guarantees rollback always works." | Registries can GC/delete artifacts; retention/backups and compatibility are needed. |
| "Copying to another registry always keeps the same digest." | True only if object bytes are preserved; transforms can alter it. |
| "Copying to another registry always changes the digest." | No; content-preserving copies can preserve digests. |
| "One PASS scan on a tag suffices for production." | Scans must bind to exact digests/platforms and actual deployments. |
| "Immutable tags completely replace storing digests." | Tag policy and digest pinning are separate layers and work best together. |
| "Green image scan means the kernel/container runtime is safe." | Host kernel/runtime and runtime privileges are separate layers. |
| "Pinning the image in a Dockerfile pins the final image." | Base digest is only an input; the built final image has its own digest. |
| "Digests stay on the registry forever." | Retention/garbage collection can remove objects. |

## 28. Self-Assessment Checklist

Check off only items you can demonstrate with an **image reference or real evidence**:

- [ ] I distinguish repository, tag, and digest.
- [ ] I know tag `latest` does not inherently mean "newest."
- [ ] I know Semantic Version tags can still be overwritten unless the registry enforces immutability.
- [ ] I write `repository@sha256:<digest>` correctly.
- [ ] I can describe the content-addressed nature of an OCI object.
- [ ] I distinguish index digests from per-platform manifest digests.
- [ ] I distinguish Docker Image ID/config digests from `RepoDigests`.
- [ ] I distinguish compressed layer digests from uncompressed DiffIDs.
- [ ] I use Docker CLI to inspect tags, digests, and image IDs in a lab.
- [ ] I can explain a case where a tag points to D1 today and D2 tomorrow.
- [ ] I know `FROM ...@sha256` pins the base yet does not make builds fully reproducible alone.
- [ ] I know how to update base digests when patches release.
- [ ] I understand Kubernetes `imagePullPolicy` defaults and limitations.
- [ ] I know `Always` does not auto-restart running Pods.
- [ ] I can verify image references in PodTemplates and runtime-resolved identities.
- [ ] I can design a CI pipeline that tests/scans/deploys the exact same digest.
- [ ] I know signing and verification must bind to exact digests and trust policies.
- [ ] I do not confuse digests with origin, signatures, or CVE status.
- [ ] I know how to manage registry immutability, push permissions, and retention.
- [ ] I understand registry mirrors can preserve or alter digests depending on representation.
- [ ] I know all deployed platforms must be scanned/attested.
- [ ] I know release artifacts and blobs must be retained for rollback.
- [ ] I distinguish a scanner PASS from approval of the actual image.
- [ ] I have completed at least three labs with outputs or interpretation tables.
- [ ] I can connect image digests with secrets, Kubernetes policies, runtime monitoring, and incident response.

## 29. Review Questions with Short Answers

1. **What is a tag?** A name that can be reassigned to a different manifest/index in a repository per registry permissions/policies.
2. **What is a digest?** A cryptographic hash of the bytes of a specific OCI/registry object, usually a manifest or image index in image references.
3. **Is `:latest` immutable?** No; it is still a tag.
4. **Is `v1.8.0` immutable under Semantic Versioning?** Not automatically; requires registry tag immutability policy.
5. **Why can Image ID and RepoDigests differ?** Image ID is typically computed from config, while registry digests reference manifests/indexes.
6. **Can one index digest cover multiple architectures?** Yes, it references multiple manifests/platforms.
7. **Does the same index digest run identical binaries on AMD64 and ARM64?** Not necessarily; the runtime selects the matching child manifest.
8. **Does digest pinning prove the internal CI team built the image?** No; requires provenance/signatures and trusted identity verification.
9. **Do digests bind scan reports to exact artifacts?** Yes, if reports record the exact digest/platform and release gates enforce matching.
10. **Does scanning D1 prove D2 is safe?** No.
11. **Does `imagePullPolicy: Always` make a tag immutable?** No.
12. **Can `imagePullPolicy: IfNotPresent` use a stale cache when a tag moves?** Yes, depending on the local image store/runtime.
13. **Does Kubernetes auto-update pull policy when switching a tag to `latest`?** Not necessarily; defaulting occurs when the object is initially created.
14. **Does pinning `FROM` pin the final image?** It pins an input; the built final image has its own digest.
15. **What must be done when a base image gets a new CVE?** Update to the patched base digest, rebuild, test/scan/sign, and deploy the new final digest.
16. **Can digest D1 become unpullable after several months?** Yes, if the object is deleted/GC'd or the registry is unavailable.
17. **Does copying artifacts across registries always preserve digests?** No; depends on bytes, media types, and transforms.
18. **Which fields belong in a release record?** Repository, top-level digest, platform mapping, commit/build, scan/SBOM, provenance, approval, timestamp.
19. **Why is tag-based rollback less reliable than digest-based rollback?** The tag may already point to a different artifact.
20. **What should tags be used for?** Human-friendly discovery, communication, and release mapping; for safe deployments, bind content using digests.
21. **Why inspect rendered manifests after Helm/GitOps?** A digest value in source files might not actually be rendered into the PodTemplate.
22. **Why is a cryptographically valid signature insufficient?** Signer identity/issuer and release policy must also be confirmed.
23. **If a tag was modified unauthorizedly, is resetting it to D1 enough?** No; verify actual workloads, check registry/CI compromise, and redeploy trusted artifacts.
24. **Does digest pinning replace seccomp and non-root?** No; artifact identity is separate from runtime process privileges.
25. **Is scanning one child of an image index enough for multi-CPU-architecture clusters?** No; verify every child manifest that can actually run.

## 30. References and Summary

Authoritative sources for self-verification, especially as Docker, Kubernetes, OCI specifications, or registry implementations evolve:

- [OCI Image Manifest Specification](https://github.com/opencontainers/image-spec/blob/main/manifest.md) — manifest structure, config, and layer descriptors.
- [OCI Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — manifest lists/indexes and platform entries.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry content distribution and reference mechanics.
- [Docker Docs — Pull an image by digest](https://docs.docker.com/reference/cli/docker/image/pull/) — image tags and immutable digest references.
- [Docker Docs — List images and digests](https://docs.docker.com/reference/cli/docker/image/ls/) — `docker image ls --digests`.
- [Docker Docs — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — image metadata, `Id`, `RepoTags`, and `RepoDigests`.
- [Docker Engine API ImageInspect schema](https://docs.docker.com/reference/api/engine/version/v1.57/schemas/ImageInspect/) — difference between Image ID and registry manifest digests.
- [Docker Buildx — imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — reading registry manifests, indexes, and platforms.
- [Docker Buildx — build](https://docs.docker.com/reference/cli/docker/buildx/build/) — building, pushing, and metadata-file output.
- [Docker Docs — Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/) — meaning of digests and content immutability.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/) — updating bases, pinning dependencies, and build design.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, digest pinning, `imagePullPolicy`, and pull cache states.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — PodTemplate/rollout/rollback semantics.
- [Kubernetes — Image pull policies](https://kubernetes.io/docs/concepts/containers/images/#image-pull-policy) — pull policy defaults and limitations.
- [Sigstore Cosign documentation](https://docs.sigstore.dev/cosign/verifying/verify/) — verifying image signatures/identities against policy.
- [SLSA framework](https://slsa.dev/) — provenance and supply-chain build integrity.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — protecting containers across the lifecycle.

**Conclusion:** **tags are mutable names, whereas digests identify the bytes of specific content objects**. Tags work well for discovery and release management, yet to test/scan/sign and deploy the **exact approved artifact**, use `repository@sha256:<digest>` and capture full context: registry, OCI media type, image index/child platforms, build metadata, provenance, SBOM/scans, retention, and runtime identity. Digest pinning must go hand in hand with controlled version upgrades: **pin to stabilize a release, update digests to receive patches, verify to guarantee origin, and monitor to prove what actually runs**. This is the foundation of secure image design in DEVSECOPS_CONTAINER_SECURITY.
