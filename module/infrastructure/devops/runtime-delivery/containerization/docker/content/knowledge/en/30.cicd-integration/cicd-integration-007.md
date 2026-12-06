# Tagging Version Metadata and Identifying Images by Digest

## Learning Objectives

After this lesson, you can:

- Distinguish **Docker image repository**, **tag**, **image ID/config digest**, **image manifest digest**, **OCI image index digest**, **layer digest**, and **Git commit SHA** without using these terms interchangeably.
- Understand why `myapp:1.4.0` helps humans select a version yet **is insufficient to lock an image's immutable content**.
- Attach OCI-standard metadata: `org.opencontainers.image.version`, `revision`, `source`, `created`, `title`, `description`, `licenses`, and other relevant fields.
- Distinguish **Docker image labels** in the config from **OCI annotations** on the image manifest/index/descriptor, and inspect each in the right place.
- Use `docker buildx build --label`/`--annotation`, Dockerfile `LABEL`, `--metadata-file`, `docker image inspect`, and `docker buildx imagetools inspect`.
- Design a CI/CD pipeline that captures version and full commit SHA from a trusted source, verifies release tags/commits, builds/tests/pushes the image, and **records the actual digest** after publishing.
- Connect **source commit → build invocation → registry artifact digest → environment/deployment** for auditing, incident investigation, and rollback.
- Recognize how multi-platform images create an **index digest** and distinct **platform manifest digests**, avoiding using a local image ID as a production reference.
- Deploy via `repository@sha256:...` when locking an artifact, explain platform selection conditions, and keep tags for version discoverability.
- Understand that labels, annotations, and digests **do not by themselves prove a trusted origin or absence of vulnerabilities**; provenance, signatures, SBOMs, policies, and verification remain required.
- Complete the local Alpine lab requiring no registry, the optional publish lab against an authorized test registry, and read evidence without exposing tokens.
- Identify common pitfalls: overwritten tags, digest mismatches between CI and runtime, missing metadata on multi-platform indexes, registry rewrites, cache drift, and deploying the wrong artifact.

## 1. Real-World Problem: Same Tag, Different Image

Suppose a pipeline runs:

~~~text
Commit A -> image registry.example.org/team/api:release
Commit B -> image registry.example.org/team/api:release
~~~

The tag `release` is only a **named reference** inside a repository. The registry can update that tag to point to a different manifest or index. A container started from commit A's build may still be running in production while CI just repointed the tag to commit B.

If the dashboard records only `image=api:release`, there is not enough data to answer:

- **Which exact content** is production currently running?
- Was the image actually built from Git commit B?
- Which deployments are affected by a CVE in image A?
- Which exact artifact should we roll back to?
- Do ARM64 and AMD64 belong to the same index?

**Good operational pattern:** A release has a **human-readable tag**, **structured metadata**, and **the actual digest of the published artifact**. Different purposes require different identifiers.

## 2. Identifier Map from Source to Runtime

~~~mermaid
flowchart LR
    GIT["Git commit SHA<br/>source revision"] --> BUILD["CI build invocation<br/>Dockerfile + BuildKit"]
    BASE["Base image + deps"] --> BUILD
    BUILD --> CONF["Image config digest<br/>image ID + labels"]
    BUILD --> MANI["OCI image manifest<br/>per-platform digest"]
    CONF --> MANI
    MANI --> INDEX["OCI image index digest<br/>if multi-platform/attestations"]
    INDEX --> TAG["Repository:tag<br/>mutable reference"]
    MANI --> REG["Registry artifact by digest"]
    INDEX --> REG
    TAG --> REG
    REG --> DEPLOY["Deployment service/container"]
    DEPLOY --> RECORD["Release record<br/>digest + platform + revision"]
    GIT --> RECORD
~~~

This diagram shows the logical relationships. In OCI, a **manifest references config and layers**, whereas an **index references manifests/descriptors**; a registry tag points to a manifest or index. Not every image has an index; that depends on platform count, attestations, and exporter behavior.

## 3. Six Identity Types Commonly Lumped Together as "Digest"

| Type | Example/Form | What Does It Identify? |
| --- | --- | --- |
| **Git commit SHA** | `a1b2...`, full SHA from VCS. | A commit object; does not itself identify a binary image. |
| **Tag** | `registry.example.org/team/api:1.4.0`. | A lookup name in the registry; can be repointed. |
| **Image ID / config digest** | `sha256:...` from `docker image inspect .Id`. | JSON image configuration object (platform-specific). |
| **Manifest digest** | `sha256:...` of an OCI/Docker image manifest. | Manifest describing config descriptor and layer descriptors for one image. |
| **Image index/manifest-list digest** | `sha256:...` of an OCI image index. | Index pointing to manifests for multiple platforms/attestations. |
| **Layer digest** | `sha256:...` of a layer blob. | One compressed layer blob referenced by a manifest; does not identify the whole image. |

**These values may all start with `sha256:`, yet CANNOT be used interchangeably.** Sharing a hash algorithm does not make the hashed objects identical.

### Reference by Digest

~~~text
registry.example.org/team/api@sha256:ACTUAL_MANIFEST_OR_INDEX_DIGEST
~~~

`ACTUAL_MANIFEST_OR_INDEX_DIGEST` is a syntax placeholder, not a valid hash. The digest must be obtained from the registry artifact or Buildx/exporter metadata and verified.

## 4. Tags: Labels for Humans to Pick Releases

You commonly see:

~~~text
team/api:1.4.0
team/api:1.4
team/api:main
team/api:sha-6f8a123
team/api:latest
~~~

| Tag Style | Benefit | Common Pitfall |
| --- | --- | --- |
| Semantic version (`1.4.0`) | Easy release notes and business comparison. | Registry can still overwrite the tag unless policy locks it. |
| Branch (`main`) | Easy tracking of branch builds. | Changes frequently on every push. |
| Commit-derived (`sha-...`) | Easy correlation with source. | Short SHAs can collide, and the tag can still be overwritten. |
| Moving alias (`stable`/`latest`) | Convenient for experiments/auto-updates. | Never guarantees "newest" or "safest" under business policy. |
| Deployment environment (`prod`) | Easy view of intended state. | Only a pointer to an artifact, not a deployment history. |

### Do Not Equate a Tag with a Build

~~~bash
# Inspects local metadata only; does not necessarily query the live registry.
docker image ls
docker image inspect --format '{{json .RepoTags}}' IMAGE_NAME
~~~

One image ID can carry multiple tags. Conversely, a tag can point to a different image/digest after another publish. **Deploying by tag alone accepts a mutable reference**, unless the registry strictly enforces immutability.

## 5. One Image Can Have Multiple Tags Simultaneously

One artifact can be published with:

~~~text
registry.example.org/team/api:1.4.0
registry.example.org/team/api:sha-a1b2c3d
registry.example.org/team/api:stable
~~~

If those tags resolve to the **same digest in the same registry/repository**, they are different names for the same top-level artifact at the moment of inspection.

Things to verify:

1. Which digest does each tag resolve to **after push**?
2. Do the tags share the same platform/index layout?
3. Does the pipeline have permission to overwrite tags?
4. Does the registry enforce immutable tags for SemVer releases?
5. When rolling back, does the record retain the immutable digest?

**Do not compute a digest by hashing the tag name.** A digest hashes the **OCI object content** (manifest or index), not the repository name or Git SHA.

## 6. Digest: Content Addressing Instead of Memorable Names

In OCI/distribution, a digest is a *content address* for an object with deterministic content. For example:

~~~text
repository:tag    -> registry resolves -> manifest/index digest
repository@digest -> registry returns the object matching that digest
~~~

If a registry returns an object whose content fails to match the requested digest, compliant clients detect the mismatch via digest verification.

### What Does a Digest Guarantee vs. Not Guarantee?

| Can Assert | CANNOT Infer |
| --- | --- |
| Returned artifact content hashes to the requested digest, if client verifies properly. | Artifact was built by a trusted author. |
| Current tag points to the observed digest at check time. | Tag will stay pointing there forever. |
| A specific manifest/index cannot be swapped while keeping the same SHA-256 digest (under standard cryptographic assumptions). | Artifact has no CVEs, malware, or secrets. |
| Pinning by digest requests the exact top-level object rather than a mutable tag. | Runtime platform, external config, and environment data are fixed. |

**Digest = content identity, not automatically trust identity.** Build origin requires provenance/signatures and a dedicated verifier policy.

## 7. How Image Manifests, Image Configs, and Layers Relate

A simplified **single-platform OCI image manifest**:

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:CONFIG_DIGEST",
    "size": 1000
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:LAYER_DIGEST",
      "size": 2000
    }
  ]
}
~~~

**This JSON illustrates structure only**; placeholders are not valid for real artifacts. The image config JSON holds runtime metadata such as `Env`, `Cmd`, `Entrypoint`, `Labels`, `User`, rootfs diff IDs, and history. The manifest holds descriptors for the config and layer blobs.

When labels in the image config change, the **config digest changes**; because the manifest references the new config digest, the **manifest digest also changes**, even if source code files did not change.

## 8. Multi-Platform: Image Index Digest and Platform Manifest Digests

An image can be published as:

~~~text
repository:1.4.0
   |
   v
OCI image index digest: sha256:<INDEX>
   |-- linux/amd64 manifest digest sha256:<AMD64>
   |-- linux/arm64 manifest digest sha256:<ARM64>
   +-- descriptors/attestations per exporter
~~~

The index is a top-level artifact pointing to platform-specific manifests. When deploying `repository@<INDEX-DIGEST>`, the runtime picks the platform manifest matching the node's OS/architecture.

**Two principles:**

1. Sharing an **index digest** does not mean every node runs identical platform layer bytes; ARM64 and AMD64 can contain different code/libraries.
2. To audit exact binaries, also record the **platform** and **manifest digest** chosen for each workload/node.

### Inspecting an Index in the Registry

~~~bash
docker buildx imagetools inspect registry.example.org/team/api:1.4.0
docker buildx imagetools inspect --raw registry.example.org/team/api:1.4.0
~~~

Replace hostname/repository with an artifact you are permitted to read. `--raw` returns the raw manifest or index JSON; for an image index, check `manifests[].platform` and `manifests[].digest`. For a single-platform manifest, the JSON contains `config` and `layers` rather than `manifests`.

## 9. `docker image inspect .Id` Is Not the Registry Manifest Digest

On an image built or pulled locally:

~~~bash
docker image inspect --format '{{.Id}}' IMAGE_NAME
docker image inspect --format '{{json .RepoDigests}}' IMAGE_NAME
~~~

| Field | Purpose | Warning |
| --- | --- | --- |
| `.Id` | Local image ID/config digest. | Never substitute for the registry manifest/index digest. |
| `.RepoTags` | Tag names attached to the local image. | Does not prove the live registry tag still points to the same object. |
| `.RepoDigests` | `repository@digest` refs known to the local Engine, usually from pull/push. | May be empty/stale; does not always reflect the latest top-level registry index. |

An image only built via `docker build -t ... .` and not pushed usually has `.Id` yet may lack `.RepoDigests`. Never take `.Id`, construct `registry/repo@<Id>`, and expect the registry to recognize it as a manifest.

**When capturing a release digest**, read it from supported build/push outputs or the registry **after pushing**, alongside repository, platform, and timestamp.

## 10. OCI Metadata: Why Also Add Version and Revision?

A digest answers **which artifact**, yet does not by itself answer **which commit built it**, **which release version**, or **where the source lives**.

An image can carry metadata:

~~~text
org.opencontainers.image.title        = payment-api
org.opencontainers.image.version      = 1.4.0
org.opencontainers.image.revision     = <full-git-sha>
org.opencontainers.image.source       = https://git.example.org/team/payment-api
org.opencontainers.image.created      = 2026-11-30T02:30:00Z
org.opencontainers.image.description  = Internal payment API
org.opencontainers.image.licenses     = Apache-2.0
~~~

`licenses` here is purely an **illustrative example**, not a real application license confirmation. Keys under `org.opencontainers.image.*` are **OCI Image Specification** conventions usable as annotations and widely used as image config labels.

**Never store secrets**, personal access tokens, private registry passwords, private SSH keys, access keys, or credential-embedded URLs in metadata: anyone authorized to pull/inspect the image can read them.

## 11. Common OCI Keys and What They Answer

| Key | Content | Usage in CI |
| --- | --- | --- |
| `org.opencontainers.image.title` | Short software/image name. | Product/service identifier. |
| `org.opencontainers.image.description` | Image description. | Helps pick the right artifact. |
| `org.opencontainers.image.version` | Packaged software version. | SemVer or release ID, never a digest. |
| `org.opencontainers.image.revision` | VCS revision identifier. | Full commit SHA of built source. |
| `org.opencontainers.image.source` | Build source code URL. | Credential-free HTTPS Git URL. |
| `org.opencontainers.image.created` | Image creation time, RFC 3339. | Build timestamp when actually recording metadata. |
| `org.opencontainers.image.url` | Product information link. | Landing/release page. |
| `org.opencontainers.image.documentation` | Usage documentation. | Managed documentation URL. |
| `org.opencontainers.image.vendor` | Distributing entity. | Team/organization name, never a token. |
| `org.opencontainers.image.licenses` | SPDX license expression. | Publish only when verified. |

**Version and revision solve two distinct problems:** `version=1.4.0` serves release semantics; `revision=40-hex-commit` serves source tracing. One commit can yield multiple images (platforms, build args, targets, bases, rebuilds), so **revision is not an image digest**.

Standard reference: [OCI Image Spec — Annotations](https://specs.opencontainers.org/image-spec/annotations/).

## 12. OCI Labels vs. Annotations: Similar Content, Different Placement

Two mechanisms often loosely called metadata:

| Mechanism | Where Stored? | How to View |
| --- | --- | --- |
| **Image config labels** | `config.Labels` map inside image configuration; included in config digest. | `docker image inspect --format '{{json .Config.Labels}}' IMAGE`. |
| **OCI manifest annotations** | `annotations` field of the manifest. | `docker buildx imagetools inspect --raw IMAGE`. |
| **OCI image index annotations** | `annotations` field on the root index. | `docker buildx imagetools inspect --raw IMAGE`. |
| **Descriptor annotations** | `annotations` field on individual index descriptors. | Read `manifests[]` inside raw index. |
| **Build provenance/SBOM attestations** | Linked evidence objects, often via OCI index/referrers. | Attestation/verifier tooling; do not confuse with labels. |

**Important:** Running `docker image inspect .Config.Labels` **does not display index annotations**. Conversely, reading index annotations does not replace inspecting labels inside each platform image config.

### The Same Key Name Can Exist at Both Levels

~~~text
Image config label:
  org.opencontainers.image.revision=a1b2...

OCI index annotation:
  org.opencontainers.image.revision=a1b2...
~~~

They may hold the same value, yet are **two different fields** in two separate OCI objects. Pipelines should verify consistency if the organization requires both.

## 13. Adding Labels with Dockerfile `LABEL`

A Dockerfile can declare static metadata:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

LABEL org.opencontainers.image.title="ci007-demo" \
      org.opencontainers.image.description="Demo metadata and digest" \
      org.opencontainers.image.vendor="Example Organization"

CMD ["sh", "-c", "echo ci007-demo"]
~~~

Static metadata fits title/description/vendor when invariant across commits. For `revision` and `version`, never hardcode a fake Git SHA into a Dockerfile shared across releases.

### Dynamic Metadata via `ARG`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG APP_VERSION
ARG VCS_REF
ARG BUILD_DATE
ARG SOURCE_URL

LABEL org.opencontainers.image.title="ci007-demo" \
      org.opencontainers.image.version="$APP_VERSION" \
      org.opencontainers.image.revision="$VCS_REF" \
      org.opencontainers.image.created="$BUILD_DATE" \
      org.opencontainers.image.source="$SOURCE_URL"

CMD ["sh", "-c", "echo ci007-demo"]
~~~

The Dockerfile frontend supports **ARG interpolation inside LABEL** per Dockerfile semantics. However:

- CI must **supply real values**; missing `ARG`s can yield empty labels and inaccurate inventory.
- `VCS_REF` comes from the actual checked-out commit being built, not guessed from a branch name.
- `BUILD_DATE` must be a valid RFC 3339 timestamp.
- Avoid `ARG` for credentials; ARG/ENV can leak via image history/build metadata.

### Two Ways to Add Labels

You can specify `LABEL` in the Dockerfile or pass `--label key=value` from the build CLI. Precedence/override rules must be explicit in the pipeline; inspect the final image config rather than assuming from the Dockerfile.

## 14. Buildx `--label`: Attaching Metadata Directly in CI

CLI example **using lab-level dummy values**, not for production deployment:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --label org.opencontainers.image.version=0.1.0 \
  --label org.opencontainers.image.revision=local-demo \
  --label org.opencontainers.image.source=https://example.org/demo \
  --tag ci007-demo:0.1.0 \
  --load .
~~~

`--load` normally loads a single-platform build result into the local Docker image store. Once succeeded:

~~~bash
docker image inspect --format '{{json .Config.Labels}}' ci007-demo:0.1.0
docker image inspect --format '{{.Id}}' ci007-demo:0.1.0
~~~

In production, `revision=local-demo` **fails traceability standards**. The lab uses this deliberately to avoid faking a real Git SHA; pipelines must substitute the verified full commit ID.

## 15. Buildx `--annotation`: Attaching Metadata to Manifest/Index

When building and **pushing** to an authorized registry:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag REGISTRY_HOST/team/api:1.4.0 \
  --label org.opencontainers.image.version=1.4.0 \
  --annotation "index:org.opencontainers.image.version=1.4.0" \
  --annotation "index,manifest:org.opencontainers.image.source=https://git.example.org/team/api" \
  --push .
~~~

**Do not run verbatim:** `REGISTRY_HOST` is a placeholder, requiring registry permissions and a multi-platform-capable builder.

Buildx supports annotation scopes:

- `manifest:` — metadata on each manifest.
- `index:` — metadata on the root image index.
- `manifest-descriptor:` — metadata on descriptors inside the index.
- `index-descriptor:` — descriptor related to the index in OCI layouts.
- Combined scopes like `index,manifest:KEY=VALUE` are supported.

Per Docker Docs, plain `--annotation key=value` defaults to **manifest**, not index. For top-level index annotations, write `index:...` and ensure **the build output actually produces an index**.

**Compatibility warning:** Docker exporter/`--load` and classic image stores do not preserve annotations the way OCI registry outputs do in all cases. For index-level annotations, prefer **pushing** and inspecting the registry; verify Buildx/BuildKit version and actual media types.

Source: [Docker Docs — Annotations](https://docs.docker.com/build/metadata/annotations/).

## 16. `created` Is the Image Timestamp, Not the Commit Timestamp

OCI `org.opencontainers.image.created` follows RFC 3339, e.g.:

~~~text
2026-11-30T02:30:00Z
~~~

It describes when the image was created and must not be confused with:

- When the Git commit was authored.
- When the CI job was queued.
- When the image was pushed to the registry.
- When deployment started.

### Reproducibility vs. Traceability

If every rebuild of the same source sets `created=now`, the image config changes → config digest and usually manifest/index digest change too. Thus two builds from the same commit **do not necessarily yield the same digest**.

For reproducible builds, workflows often use a normalized timestamp (such as `SOURCE_DATE_EPOCH`) and control other nondeterminism sources. Still, never **fabricate build times** to pretend an artifact is freshly built, nor rely on a fixed timestamp alone as proof that rebuilds match.

Record the **actual pipeline build/publish timestamp** in the release record and metadata consistently with deterministic build policies.

## 17. Defining a Repository Version/Revision Convention

A clean convention:

~~~text
Product version:     1.4.0
Git revision:        full 40-char SHA (Git SHA-1 repo) or repo object ID
Published tags:      1.4.0, sha-<short-sha>
Image source:        credential-free HTTPS repository URL
Build provenance:    CI run ID, builder, invocation, materials
Registry reference:  repository@sha256:<actual digest>
~~~

Do not assume every Git repository uses 40-character SHA-1 forever: Git supports different object formats. In real CI, capture the **full commit object ID** from GitHub/Git and verify it matches the checked-out source.

### Versions Need Not Be SemVer

- Internal apps may use date-based releases.
- Infrastructure tools may use build numbers.
- A monorepo may build multiple services from one commit with **different product versions**.

**Enforce a consistent contract:** version identifies the **packaged software**, revision identifies source code, and digest identifies the published build.

## 18. Minimum Traceability Chain in CI/CD

~~~text
Git repository + commit + trusted ref
   |
   v
Build ID / job run + Dockerfile + dependency/base inputs
   |
   v
Image labels/annotations: version, revision, source
   |
   v
Registry push -> actual top-level digest (+ platform manifests)
   |
   v
Release record: tag, digest, commit, run ID, signature/provenance
   |
   v
Deployment by digest -> env, service, owner, time
~~~

If any link breaks, investigation becomes harder:

- Only Git SHA: no exact artifact digest built from that commit.
- Only tag: no certainty a month-old deployment still matches where the tag points now.
- Only digest: artifact identity exists without VCS source or trust context.
- Only label `revision`: image creator could assert any arbitrary string.

**Good traceability links multiple pieces of evidence rather than overloading one ID string.**

## 19. Image Names in CI: Repository, Registry, and Namespace

~~~text
REGISTRY/OWNER/REPOSITORY:TAG
REGISTRY/OWNER/REPOSITORY@sha256:DIGEST
~~~

Examples:

~~~text
ghcr.io/example-org/payment-api:1.4.0
ghcr.io/example-org/payment-api@sha256:<actual-digest>
~~~

Docker Hub allows shorthand names when registry/namespace are omitted. In pipelines, **use fully qualified references** to avoid ambiguity across Docker Hub, GHCR, internal registries, and registry mirrors.

Never take the registry namespace from untrusted PR inputs. Publishing pipelines must use **allowlisted destinations** and least-privileged credentials.

## 20. `buildx --metadata-file`: Reading the Digest Directly from Build Output

Docker Buildx supports:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag ci007-demo:0.1.0 \
  --metadata-file build-metadata.json \
  --load .
~~~

Output is written as JSON. A **trimmed** example may look like:

~~~json
{
  "containerimage.config.digest": "sha256:ACTUAL_CONFIG_DIGEST",
  "containerimage.digest": "sha256:ACTUAL_EXPORTED_IMAGE_DIGEST",
  "containerimage.descriptor": {
    "mediaType": "application/vnd.oci.image.manifest.v1+json",
    "digest": "sha256:ACTUAL_EXPORTED_IMAGE_DIGEST"
  }
}
~~~

This structure illustrates placeholders; **field availability and object shapes depend on Buildx version, exporter, and output**. Docker Docs include `containerimage.digest`, `containerimage.config.digest`, and `containerimage.descriptor`. The metadata file's parent directory must already exist and be writable.

### Never Rely on a Field Name While Ignoring Context

- `containerimage.config.digest` is the **config object digest**.
- `containerimage.digest` is the digest Buildx reports for that build's **image output descriptor**.
- `containerimage.descriptor.mediaType` indicates whether it is a **manifest** or **index**; read it before recording.
- With `--push`, confirm the actual digest **in the registry** and store repository, platform, and tag bindings.
- With `--load`, publishing is not guaranteed; local build metadata **is not automatically a digest existing in the registry**.

Never treat build log lines like "exporting layers" or `--iidfile` as proof of a successful registry push.

## 21. After Pushing, How Should the Digest Be Captured and Stored?

CLI example in a CI environment **authorized to publish to a test registry**:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag REGISTRY_HOST/team/api:1.4.0 \
  --metadata-file publish-metadata.json \
  --push .
~~~

After the command **exits 0**, read:

~~~bash
jq -r '."containerimage.digest"' publish-metadata.json
jq -r '."containerimage.descriptor".mediaType' publish-metadata.json
docker buildx imagetools inspect REGISTRY_HOST/team/api:1.4.0
~~~

The value recorded in the release ledger must be the actual digest confirmed by the exporter/registry, **never a self-generated hash**. Verify exact registry, repository, and platforms, especially when CI publishes the same artifact to multiple registries.

If `jq` is unavailable, use a reliable JSON parser from your shell/CI platform rather than brittle `grep -o` parsing.

### Why Query the Registry Back?

Beyond verifying push completion, it catches:

- Build/push succeeded yet targeted the wrong repository.
- Another pipeline already moved that tag.
- Registry holds an unexpected image index/multi-platform layout.
- Push credentials work while the deployment cluster lacks pull credentials.

**Release evidence should capture digest, tag, registry, CI run ID, and timestamp** alongside verification results.

## 22. `docker buildx imagetools inspect`: Verifying Registry Artifacts

~~~bash
docker buildx imagetools inspect REGISTRY_HOST/team/api:1.4.0

# Raw index/manifest JSON from registry:
docker buildx imagetools inspect --raw REGISTRY_HOST/team/api:1.4.0

# Once you have the actual digest:
docker buildx imagetools inspect \
  REGISTRY_HOST/team/api@sha256:ACTUAL_DIGEST
~~~

### Interpreting the JSON

| Root Contains | Object Likely Is | Fields to Inspect |
| --- | --- | --- |
| `manifests[]` | OCI image index or Docker manifest list. | `mediaType`, `manifests[].digest`, `platform`, `annotations`. |
| `config` and `layers[]` | OCI/Docker image manifest. | `config.digest`, `layers[].digest`, `annotations`. |
| `annotations` on root index | Index-level metadata. | Verify version/source/revision published at that level. |
| `annotations` inside manifest | Manifest-level metadata. | Do not confuse with image config labels. |

Do not swap `docker manifest inspect` and `docker buildx imagetools inspect` arbitrarily in scripts: platform/annotation/output support varies by CLI version. Pick one CLI and add **JSON schema checks** in the pipeline.

## 23. Exporting Metadata-Rich Images via GitHub Actions

Docker maintains GitHub Actions for metadata, registry login, Buildx setup, and build/push:

- **`docker/metadata-action`:** Generates image tags, versions, and OCI labels/annotations from GitHub event/Git metadata.
- **`docker/setup-buildx-action`:** Initializes the Buildx builder on the runner.
- **`docker/login-action`:** Authenticates to the registry for pushing.
- **`docker/build-push-action`:** Builds and pushes, returning **digest** and metadata outputs on success.

**You do not need to hand-roll all version/short-SHA parsing logic** when the CI platform provides a trusted, well-suited action. Still verify event trustworthiness and permissions before publishing.

### Sample GitHub Actions Workflow for a Trusted Repository

Assume the image is a demo app in an organization-managed repository. The file below **is solely a template to adapt**, not created or run automatically in this task:

~~~yaml
name: publish-image

on:
  push:
    branches: [main]
    tags: ["v*"]

permissions:
  contents: read
  packages: write

jobs:
  publish:
    runs-on: ubuntu-latest
    steps:
      - name: Set up Buildx
        uses: docker/setup-buildx-action@v4

      - name: Derive OCI tags and labels
        id: meta
        uses: docker/metadata-action@v6
        with:
          images: ghcr.io/example-org/ci007-demo
          tags: |
            type=ref,event=branch
            type=semver,pattern={{version}}
            type=sha,format=long
          labels: |
            org.opencontainers.image.title=ci007-demo
            org.opencontainers.image.source=${{ github.server_url }}/${{ github.repository }}
            org.opencontainers.image.revision=${{ github.sha }}

      - name: Login to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and publish image
        id: build
        uses: docker/build-push-action@v7
        with:
          platforms: linux/amd64
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          provenance: mode=min
          sbom: true

      - name: Record published digest
        env:
          IMAGE_REPO: ghcr.io/example-org/ci007-demo
          IMAGE_DIGEST: ${{ steps.build.outputs.digest }}
        run: |
          case "$IMAGE_DIGEST" in
            sha256:*) printf 'Published: %s@%s\n' "$IMAGE_REPO" "$IMAGE_DIGEST" ;;
            *) echo 'Missing image digest' >&2; exit 1 ;;
          esac
~~~

### Limitations of the Sample Workflow

1. Replace `example-org/ci007-demo` with an owned GHCR repository and configure package write permissions.
2. This workflow **triggers only on pushes to `main` or Git tags**, never publishing directly from untrusted pull requests.
3. Docker Actions list **major versions documented by Docker Docs at authoring time**; production should pin **full commit SHAs** of reviewed actions and track updates/security advisories.
4. **`context` is omitted** in the sample: Build Push Action defaults to a **workflow-event Git context**, needing no `actions/checkout`. If earlier steps generate/modify files to include, check out the repo and specify `context: .` as a **path context**; adding `context: .` without checkout leaves project files missing on the runner.
5. `sbom: true` and `provenance: mode=min` add metadata/attestations; verify storage/registry/permissions per policy.
6. The job lacks unit/integration tests, vulnerability/license gates, signing, release approvals, and deployment; **never treat it as a complete production pipeline**.
7. Printing the digest in logs **does not persist a durable release record**. CI must write the digest to a release artifact/deployment manifest or trusted downstream output.

Source: [Docker Docs — Manage tags and labels with GitHub Actions](https://docs.docker.com/build/ci/github-actions/manage-tags-labels/).

## 24. Which Tags Can Metadata Action Generate?

In the workflow:

~~~yaml
tags: |
  type=ref,event=branch
  type=semver,pattern={{version}}
  type=sha,format=long
~~~

Meaning:

- Pushing branch `main` → tag `main`.
- Pushing SemVer Git tag `v1.4.0` → version tag `1.4.0`, once parsed by the action.
- Any matching event → tag shaped `sha-<full-sha>`.

Actual generated tags depend on event, filters, priority, and `metadata-action` flavor settings. **Never guess version output from a branch name** when the pipeline runs on a tag, PR, or detached HEAD.

### Automatic Version Label

Docker Metadata Action can generate `org.opencontainers.image.version` alongside standard metadata labels. With multiple tags, the action uses priority order to pick the representative version value; it **does not necessarily pick the "highest number"** as humans might guess.

For formal SemVer releases, verify `steps.meta.outputs.version`, `tags`, and `labels` before pushing, and cross-check against the Git tag created from trusted source.

### Do Not Auto-Attach `latest` on Every Event

The action's `flavor.latest` logic can automatically add `latest` for certain semver/ref tags. That can violate release policies wanting `latest` reserved solely for approved GA releases. Disable it with `flavor: latest=false` per action docs when unwanted.

**Tags help pick a release; digests lock the artifact.**

## 25. Metadata Action and Annotations: Pick the Right Level

Metadata Action outputs `annotations` in addition to `labels`. In Build Push Action:

~~~yaml
- name: Derive OCI metadata
  id: meta
  uses: docker/metadata-action@v6
  with:
    images: ghcr.io/example-org/ci007-demo
  env:
    DOCKER_METADATA_ANNOTATIONS_LEVELS: manifest,index

- name: Build/push
  uses: docker/build-push-action@v7
  with:
    push: true
    tags: ${{ steps.meta.outputs.tags }}
    labels: ${{ steps.meta.outputs.labels }}
    annotations: ${{ steps.meta.outputs.annotations }}
~~~

This is a **snippet**, not a standalone workflow. `DOCKER_METADATA_ANNOTATIONS_LEVELS` defaults to `manifest`; to populate the **index**, set `manifest,index`. The build must produce an index when index-level annotations are used; unsupported registries/exporters may fail the build or push.

### Why Do Some Registry UIs Hide Metadata?

- The UI reads **image index** annotations, whereas CI attached only manifest annotations.
- The UI displays only image config labels.
- The registry/Buildx emitted a Docker manifest list instead of an OCI image index per configuration.
- Attestations added extra descriptors whose layout the UI does not parse.
- CI forgot to pass `annotations: ...` even though metadata-action generated them.

**Never manually patch manifest JSON in a registry just to "make it show up"** without accounting for content addressing: editing metadata changes the object's digest.

## 26. Git Revision Source: Never Attach the Wrong Commit in CI

A CI event can involve several distinct SHAs:

~~~text
Git commit merged into main
Git tag object / annotated tag
Pull request head SHA
Pull request merge SHA
Submodule commits
Build context Git ref
~~~

`org.opencontainers.image.revision` should reflect the **actual source used by BuildKit**, not just an arbitrary environment variable with SHA in its name.

### Three Hazards

1. The pipeline checks out commit A while `GITHUB_SHA` points to commit B due to build context or rerun semantics.
2. A job fetches the latest branch tip after pipeline trigger, differing from the approved commit.
3. Build Push Action's default Git context fetches source from the event ref, **excluding files modified earlier in the job**.

### Good Practices

- Use a single immutable source for both revision metadata and build context.
- When using a Git context, record BuildKit/Actions' exact Git ref resolution.
- When using a path context, check out the exact commit ID—never a floating branch—for release builds.
- For annotated Git tags, peel to the target commit rather than recording the tag-object hash as source commit if policy expects the commit.
- Store build input provenance or source checksums to corroborate the revision label.

**Never treat a pipeline-written `revision` label as cryptographic proof that binaries came from that commit.** Verify provenance/signatures via separate trust roots and policy.

## 27. Build Metadata vs. Provenance and SBOM

| Component | Primary Question | Trustworthiness / Limits |
| --- | --- | --- |
| Tag/version | What is this release called? | Human-friendly, potentially mutable. |
| OCI labels/annotations | What title/source/revision does the artifact declare? | Self-declared metadata, unverified. |
| Digest | Which content object is referenced? | Content integrity when client verifies; does not prove builder identity. |
| Provenance attestation | How did builder/source/materials/invocation create it? | Requires trust/signature verification and valid predicate. |
| SBOM attestation | Which components/dependencies are recorded? | Coverage and accuracy depend on scanner/scope. |
| Image signature | Which identity/key vouches for the artifact/attestation? | Must verify issuer, identity, trust policy, and digest. |
| Deployment inventory | Which artifact actually runs in each environment? | Must collect and reconcile runtime state, not just CI records. |

For instance, an attacker can build an image labeled `org.opencontainers.image.revision=<trusted-commit>`. The label looks valid yet **does not prove the image came from the trusted commit**.

### Multi-Layered Supply-Chain Assurance

**A release is acceptable** when:

1. Source commit/tag is reviewed and approved.
2. CI builder identity, input sources, and artifact digest have verified provenance.
3. Image passes policy scans/evaluations with an SBOM bound to the exact digest.
4. Signature/identity verification passes trust rules.
5. Deployment uses the approved digest without re-resolving mutable tags last minute.
6. Runtime inventory and SLO checks confirm workloads run the right release.

Not every lab must execute live signing; **never claim a lone digest already provides all those other verification steps**.

## 28. GitHub Actions Permissions and Protecting Publish Jobs

When pushing to GHCR:

~~~yaml
permissions:
  contents: read
  packages: write
~~~

This sample grant permits reading the repo and publishing packages at workflow/job level. Guardrails:

- **Never let untrusted PRs run publish jobs holding write secrets.**
- Use `if`/branch/tag protections, environment approvals, and separate PR validation from release publishing.
- Avoid `pull_request_target` building untrusted code with write tokens lacking isolation.
- Minimize token scopes; avoid unnecessary long-lived PATs.
- Never print/export `GITHUB_TOKEN` or cloud credentials into Docker labels, build args, annotations, or metadata JSON.
- Pin reusable GitHub Actions to reviewed full commit SHAs rather than major tags in production.

### CI Having Push Rights Does Not Mean the Image Is Safe

Consider:

- Who can edit workflows and Dockerfiles?
- Who can retag or overwrite images in the registry?
- Who controls runner/builder state and Docker sockets?
- Registry package visibility (private/public) and metadata exposure.
- Whether the build context contains secrets or untrusted files.
- Whether the same attacker can tamper with the digest/tag saved in the release record.

**Critical security boundary:** building untrusted code on a privileged runner holding Docker daemon/registry access is a supply-chain hazard, not merely a tagging mistake.

## 29. Why Can Rebuilding the Same Source Produce a Different Digest?

Never assume "different digest = tampered code" before checking sources of variance:

| Source of Variance | Example |
| --- | --- |
| Base image tag changed | `FROM alpine:3.21` resolved to a newer patch image. |
| Package repository | `apk add`/`pip install` picked a different version over time. |
| Build args/labels | `created=now`, `revision`, flags, or vendor metadata changed. |
| Dockerfile/context | File timestamps, generated files, ignored files, build environment. |
| Platform | `linux/amd64` vs `linux/arm64`. |
| Compression/media types | Manifest/layer serialization or exporter settings differed. |
| SBOM/provenance attestations | Index/descriptors changed even with equivalent runtime filesystems. |
| Registry copy/repackage | Some operations alter manifest bytes, recompress, or convert media types. |
| Build tools | Dockerfile frontend/BuildKit version, nondeterministic compilers/linkers. |

**Never assume the same Git SHA always yields the same digest.** Guaranteeing bit-for-bit identity requires reproducibility controls, pinned materials, deterministic settings, and provenance comparison.

### Classifying During Investigation

- **Tag points to new digest** → new publish/retag or registry behavior changed.
- **Config digest changed** → labels/env/cmd/history/rootfs config differed.
- **Layer digest changed** → filesystem layers or compression/serialization differed.
- **Manifest digest changed while layer/config refs match** → manifest bytes, media types, or annotations differed.
- **Index digest changed while child manifests match** → descriptor order, annotations, or attestations changed.

Never compare `docker image inspect .Id` against a top-level registry digest and declare registry corruption.

## 30. Can a Digest Be Reused Across Registries?

Suppose an image is pushed to:

~~~text
registry-a.example.org/team/api:1.4.0
registry-b.example.org/team/api:1.4.0
~~~

If **top-level OCI object bytes are identical**, the digest can match even across different registry/repo names. In practice, however, copy/push tools or registries may:

- Construct a new index/manifest.
- Alter media types or compression.
- Add or drop annotations/attestations.
- Copy only selected platforms instead of full multi-platform descriptors.

Then digests can **differ even when the app runs identically**. Re-read the digest **at each registry** and store the complete reference per destination.

### Never Extrapolate from One Push to Another

If CI pushes simultaneously to two registry destinations via build-push-action, verify the output digest against each published repository. An internal inventory record may track:

~~~yaml
# Illustrates internal release inventory, not an OCI standard.
release: "1.4.0"
source_revision: "FULL_GIT_COMMIT_ID"
primary_registry_ref: "registry-a.example.org/team/api@sha256:ACTUAL_DIGEST_A"
mirror_registry_ref: "registry-b.example.org/team/api@sha256:ACTUAL_DIGEST_B"
verification: pending
~~~

**Never copy `ACTUAL_DIGEST_A` onto B** solely because the application version matches; verify artifact B independently.

## 31. How Should Digests Flow from CI into Deployment Manifests?

A safe pipeline passes **digest references** to deployment:

~~~text
CI publish:
  image=registry.example.org/team/api:1.4.0
  digest=sha256:<REGISTRY_TOP_LEVEL_DIGEST>

Release artifact:
  image_ref=registry.example.org/team/api@sha256:<REGISTRY_TOP_LEVEL_DIGEST>

Deploy:
  use image_ref from the approved release artifact
~~~

### Compose Example

~~~yaml
services:
  api:
    image: "registry.example.org/team/api@sha256:ACTUAL_DIGEST"
    ports:
      - "127.0.0.1:18007:8080"
~~~

`ACTUAL_DIGEST` is a placeholder. Substitute a real digest for an approved app; the host loopback port suits lab/staging testing if the app listens on 8080.

### Docker CLI Example

~~~bash
docker pull REGISTRY_HOST/team/api@sha256:ACTUAL_DIGEST
docker run --rm REGISTRY_HOST/team/api@sha256:ACTUAL_DIGEST
~~~

Do not run verbatim; real long-running services require ports, env, secrets, and resources. For multi-platform image indexes, pulling by top-level digest still picks the matching platform manifest. To audit actual bytes on a node, also capture the selected manifest/platform identity.

## 32. GitOps and Tag Drift: Rollouts Can Change Unexpectedly

If a GitOps manifest specifies:

~~~yaml
services:
  api:
    image: "registry.example.org/team/api:stable"
~~~

then the GitOps commit **never changes** while the registry tag `stable` can be repushed. A rollout, re-pull, or new node can silently pull a different artifact unseen in Git history.

### Ways to Curb Drift

- Pin images by digest in reviewed deployment manifests.
- Keep human-friendly version tags alongside in release records/UIs.
- Where an admission/policy engine exists, enforce image registry/repo, digest, and signer identity.
- Compare desired digests against runtime-resolved digests per environment.
- Roll out new releases via intentional, reviewed digest updates in Git.
- Roll back to an **existing old digest**, never a mutable `previous` tag.

**The manifest's Git commit and the image digest are distinct identities.** Audit both.

## 33. When Can CI Declare a Publish Successful?

| Step | Expected Evidence |
| --- | --- |
| Source | Trusted ref/commit SHA and workflow run ID. |
| Build/test | Tests executed against the exact source/build context version. |
| Tag generation | Tags validly constructed, no collisions or unauthorized overwrites. |
| Metadata | OCI labels report accurate version/revision/source. |
| Publish | Buildx/exporter exited cleanly; target registry repository matches. |
| Digest | Valid hash returned and top-level artifact verified in registry. |
| Multi-platform | Exact required platforms/manifests/index present; no missing architecture. |
| Attestations | SBOM/provenance retrievable and verified when policy requires. |
| Identity/trust | Artifact/signature verification passes trust roots. |
| Handoff | Release record stores digest and environment deployment consumes that exact ref. |

**A log line saying "Pushing layers ... done" is insufficient:** the job can still fail pushing the manifest/index or attestations; verify exit codes and live registry state.

## 34. Structured Release Records

An internal record linking Git, CI, artifact, and runtime:

~~~yaml
# CUSTOM schema example for release inventory.
service: ci007-demo
release: "1.4.0"
source:
  repository: "https://git.example.org/team/ci007-demo"
  revision: "FULL_SOURCE_COMMIT_ID"
build:
  pipeline_run_id: "RUN_ID_FROM_CI"
  builder: "buildx-builder-id"
  recorded_at: "2026-11-30T04:00:00Z"
artifact:
  registry: "registry.example.org"
  repository: "team/ci007-demo"
  published_tag: "1.4.0"
  top_level_media_type: "application/vnd.oci.image.index.v1+json"
  index_digest: "sha256:ACTUAL_INDEX_DIGEST"
  platforms:
    linux/amd64: "sha256:ACTUAL_AMD64_MANIFEST_DIGEST"
    linux/arm64: "sha256:ACTUAL_ARM64_MANIFEST_DIGEST"
  signature_verification: "pending"
deployment:
  environment: staging
  owner: "team-app"
  desired_ref: "registry.example.org/team/ci007-demo@sha256:ACTUAL_INDEX_DIGEST"
~~~

`ACTUAL_*` and `FULL_SOURCE_COMMIT_ID` are placeholders. Persist real records only from CI/registry/manifest outputs. Timestamps here are illustrative, not from a pre-existing artifact.

### Why Are Supplementary Records Needed?

OCI labels typically omit business owner, deployment environment, and CI approvals. An index contains multiple platform manifests. **Release records connect governance information to the artifact digest** rather than replacing image metadata.

## 35. How a Bash CI Script Captures Input Metadata

Inside a Git repository checked out to the **exact commit**:

~~~bash
set -eu
REVISION="$(git rev-parse HEAD)"
SOURCE_URL="https://git.example.org/team/api"
APP_VERSION="1.4.0"
BUILD_DATE="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

printf 'revision=%s\nversion=%s\ncreated=%s\n' \
  "$REVISION" "$APP_VERSION" "$BUILD_DATE"
~~~

### Input Checks

- `git rev-parse HEAD` is trustworthy only when the working tree/checkout holds the exact build source.
- Verify working tree/commit/lockfile policies before building; never build from an unverified dirty directory.
- If triggered by a release tag, verify both the tag object and target commit are approved.
- Never feed user-controlled `APP_VERSION` strings straight into tags/registry paths.
- UTC timestamps follow RFC 3339 format; deterministic builds require a separate timestamp policy.

### Illustrative Build Command

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --build-arg "APP_VERSION=$APP_VERSION" \
  --build-arg "VCS_REF=$REVISION" \
  --build-arg "BUILD_DATE=$BUILD_DATE" \
  --build-arg "SOURCE_URL=$SOURCE_URL" \
  --label "org.opencontainers.image.revision=$REVISION" \
  --tag "ci007-demo:$APP_VERSION" \
  --load .
~~~

This is a local example with no registry push. Real metadata must be verified with `docker image inspect` afterward. If the Dockerfile also declares labels, build-time overrides follow Dockerfile/CLI semantics; **inspect the final output** to confirm.

## 36. Why Use Full SHA in Labels Yet Short SHA in Tags?

A full Git commit ID identifies revisions unambiguously and works reliably with history-tracing tools. Short SHAs are convenient to read, yet unsuitable as permanent primary keys across a project's life (collision risk grows with commit count).

Sample convention:

~~~text
OCI revision label:  full Git commit object ID
Readable tag:        sha-<short-sha> or sha-<full-sha>
Image digest:        actual content digest of the artifact
Release version:     approved SemVer
~~~

Never rely on a `sha-...` tag as proof an image came from that commit. Anyone with push access to that repo can create the tag and forge an OCI revision label. **Digest + verified provenance/signatures** raise assurance when policy requires it.

## 37. How Dockerfile Metadata Affects Cache and Digests

Consider:

~~~dockerfile
FROM alpine:3.21

ARG VCS_REF
LABEL org.opencontainers.image.revision="$VCS_REF"

RUN echo "hello image" > /hello.txt
CMD ["cat", "/hello.txt"]
~~~

Changing only `VCS_REF` alters BuildKit metadata/config, producing a new digest; depending on Dockerfile frontend/cache keys, `ARG`/`LABEL` placement can also affect downstream step cache keys.

### Dockerfile Ordering

- Place stable dependency installation steps before frequently changing `ARG`s in stages/layers that do not need them, preserving semantics.
- Do not blindly "shove all labels to the end" if metadata must live on the final stage; **`LABEL` belongs on the final image**.
- Use multi-stage builds to separate build toolchains from runtime; manage metadata on the **final stage**.
- Even if only version/revision changed while application bytes stayed identical, a **new image config digest** is expected—that is content addressing working properly, not a bug.

**Cache optimization must never trade away accurate metadata or traceability.**

## 38. Why Retain Both OCI Labels and Artifact Digests?

Compare:

~~~text
Image A:
  version=1.4.0
  revision=commit-X
  digest=sha256:A

Image B:
  version=1.4.0
  revision=commit-X
  digest=sha256:B
~~~

Both images **claim** the same version and source revision yet differ in artifact bytes/manifests—due to base image, toolchain, timestamp, dependencies, or unauthorized replacement.

Conversely:

~~~text
Image C:
  digest=sha256:C
  version field missing
~~~

Having only the digest tells you **what** it is, yet operators struggle to see **what release it belongs to**. Therefore:

1. **Tags** support release UX.
2. **Labels/annotations** aid finding source/version/owner.
3. **Digests** lock content identity.
4. **Provenance/signatures** verify build origin.
5. **Deployment records** connect releases to live environments.

Never substitute any single field for all other layers.

## 39. Lab A — Scope and Safety Prerequisites

This lab builds a **small Alpine image** with two sets of version/revision labels, inspects local image IDs, verifies labels, and explains why **a registry manifest digest does not exist yet**.

### Prerequisites

- Docker Engine/Buildx in an authorized local/lab environment running **Linux container mode**.
- Permission to pull `alpine:3.21` or use a cached copy.
- Enough disk space for a small image and build cache.
- Image tags `ci007-demo:0.1.0` and `ci007-demo:0.1.1` are unused by other work; pick a new prefix if they already exist.
- Never target production Docker contexts or unauthorized remote Engines.
- No registry pushes, named volumes, sensitive host directory mounts, or Docker socket mounts.
- `docker buildx` examples use Bash/Zsh/WSL syntax; PowerShell has different line-continuation/quoting rules.

### Read-Only Preflight

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker version
docker buildx version
docker image ls ci007-demo
~~~

**Never delete existing same-named images** unless certain they belong to your lab; pick a unique prefix before continuing.

### Create Dedicated Lab Directory

~~~text
ci007-lab/
├── Dockerfile
└── .dockerignore
~~~

Learners create these files in their own lab directory. In the current lesson-authoring workflow, do not create them inside the module source tree.

## 40. Lab B — Dockerfile with Static and Dynamic Metadata

Create `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG APP_VERSION=dev
ARG VCS_REF=unknown
ARG BUILD_DATE=1970-01-01T00:00:00Z
ARG SOURCE_URL=https://example.org/ci007-demo

LABEL org.opencontainers.image.title="ci007-demo" \
      org.opencontainers.image.description="Metadata and digest lab" \
      org.opencontainers.image.version="$APP_VERSION" \
      org.opencontainers.image.revision="$VCS_REF" \
      org.opencontainers.image.created="$BUILD_DATE" \
      org.opencontainers.image.source="$SOURCE_URL"

WORKDIR /app
RUN printf 'application=ci007-demo\n' > /app/version.txt
CMD ["cat", "/app/version.txt"]
~~~

Create `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
secrets/
build-metadata*.json
output/
~~~

**Note on defaults:** `VCS_REF=unknown` and dummy timestamps exist solely so the lab is self-contained; production **must supply real revisions** and timestamps per build policy. Never ship dummy defaults as real release metadata.

### Why Such a Minimal Dockerfile?

- `FROM alpine:3.21` uses a real base image fetched from the registry when uncached.
- `RUN printf` writes one tiny file without external downloads.
- `LABEL` holds the metadata you will inspect.
- `CMD` prints non-sensitive output and exits 0.
- No registry push is required to inspect **image config labels**; however, local labs **cannot verify registry digests**.

## 41. Lab C — Build Version A and Inspect Labels

Inside `ci007-lab`:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --build-arg APP_VERSION=0.1.0 \
  --build-arg VCS_REF=lab-revision-A \
  --build-arg BUILD_DATE=2026-11-30T00:00:00Z \
  --tag ci007-demo:0.1.0 \
  --metadata-file build-metadata-a.json \
  --load .
~~~

### Inspect the Image

~~~bash
docker image inspect --format '{{.Id}}' ci007-demo:0.1.0
docker image inspect --format '{{json .Config.Labels}}' ci007-demo:0.1.0
docker image inspect --format '{{json .RepoDigests}}' ci007-demo:0.1.0
docker run --rm ci007-demo:0.1.0
~~~

**Expected:**

- Labels contain `version=0.1.0`, `revision=lab-revision-A`, `created=2026-11-30T00:00:00Z`.
- `docker run` prints `application=ci007-demo`.
- `.Id` prints the local image ID/config digest.
- `.RepoDigests` is likely empty because the image was never pushed/pulled via a registry reference.

**Never conclude** "take `.Id` and prepend `repo@` to pull it from a registry". That distinction is central to this lesson.

### Read Buildx Metadata

~~~bash
cat build-metadata-a.json
~~~

If `jq` is installed:

~~~bash
jq -r '."containerimage.config.digest" // "not-reported"' build-metadata-a.json
jq -r '."containerimage.digest" // "not-reported"' build-metadata-a.json
jq -r '."containerimage.descriptor".mediaType // "not-reported"' build-metadata-a.json
~~~

Fields vary across Buildx/exporter versions; never force the lab to PASS if an optional field is absent. Record tool version, actual output, and descriptor type.

## 42. Lab D — Change Revision While Keeping Source Identical

Build version B keeping the **exact same Dockerfile and RUN/CMD**, changing only version/revision metadata:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --build-arg APP_VERSION=0.1.1 \
  --build-arg VCS_REF=lab-revision-B \
  --build-arg BUILD_DATE=2026-11-30T00:00:00Z \
  --tag ci007-demo:0.1.1 \
  --metadata-file build-metadata-b.json \
  --load .
~~~

Compare local IDs:

~~~bash
docker image inspect --format '{{.Id}}' ci007-demo:0.1.0
docker image inspect --format '{{.Id}}' ci007-demo:0.1.1

docker image inspect --format '{{json .Config.Labels}}' ci007-demo:0.1.0
docker image inspect --format '{{json .Config.Labels}}' ci007-demo:0.1.1
~~~

### What Should Happen?

By OCI structure, changing `LABEL` in the config **must change the config digest** (assuming both exports/labels actually differ). Filesystem layers can stay byte-identical, yet the updated image config yields a distinct image ID.

**Do not assume both build-metadata files report the same manifest digest.** Build metadata describes artifacts carrying different metadata.

### Learner Verification Table

| Property | Build A | Build B |
| --- | --- | --- |
| Tag | `0.1.0` | `0.1.1` |
| Version label | From inspect | From inspect |
| Revision label | `lab-revision-A` | `lab-revision-B` |
| Local image ID/config digest | Record observed | Record observed |
| File content from `docker run` | Record observed | Record observed |
| Registry manifest digest? | **Not pushed yet** | **Not pushed yet** |

**Takeaway:** Metadata is part of the image content. "Same source code" and "same image digest" are not equivalent statements.

## 43. Lab E — Inspecting Metadata with PowerShell

If running Docker Desktop from Windows PowerShell, use a single line instead of Bash `\`:

~~~powershell
docker buildx build --platform linux/amd64 --build-arg APP_VERSION=0.1.0 --build-arg VCS_REF=lab-revision-A --build-arg BUILD_DATE=2026-11-30T00:00:00Z --tag ci007-demo:0.1.0 --metadata-file build-metadata-a.json --load .
docker image inspect --format '{{.Id}}' ci007-demo:0.1.0
docker image inspect --format '{{json .Config.Labels}}' ci007-demo:0.1.0
~~~

Reading JSON metadata in PowerShell:

~~~powershell
$meta = Get-Content -LiteralPath .\build-metadata-a.json -Raw | ConvertFrom-Json
$meta.'containerimage.config.digest'
$meta.'containerimage.digest'
$meta.'containerimage.descriptor'.mediaType
~~~

Reading specific OCI labels via Docker CLI:

~~~powershell
docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.version"}}' ci007-demo:0.1.0
docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' ci007-demo:0.1.0
~~~

**Never use PowerShell `Get-FileHash Dockerfile` as an image digest.** Hashing the Dockerfile identifies one input file, not the built OCI manifest/config.

## 44. Lab F — Clarify Image ID vs. Registry Digest via Read-Only Inspection

Even before publishing your lab image, you can inspect a **public registry image** your organization permits accessing, e.g.:

~~~bash
docker buildx imagetools inspect alpine:3.21
docker buildx imagetools inspect --raw alpine:3.21
~~~

Inspect:

- `mediaType`: index/manifest list or single-platform manifest.
- `manifests[].platform` if it is an index.
- `manifests[].digest` per platform.
- `annotations` if present.

Then, on a locally pulled `alpine:3.21`:

~~~bash
docker image inspect --format '{{.Id}}' alpine:3.21
docker image inspect --format '{{json .RepoDigests}}' alpine:3.21
~~~

**Do not expect the two digests to match.** `.Id` is the local platform-specific image's config digest, whereas the registry reference is usually a manifest/index digest. If not pulled locally yet, `docker image inspect` returns not found and requires pulling per policy.

### Temporal Warning

Image tag `alpine:3.21` can change across patch/security updates. When comparing outputs across days, record timestamps and actual digests rather than relying on the tag as proof of which build you pulled.

## 45. Lab G — Conditional Publish to a Test Registry

This section is **optional**: perform only if you have a test registry/repository with push permission; never push to organizational production registries without authorization.

### Before Publishing

1. Confirm account, registry namespace, and permissions.
2. Confirm the Docker context uses an authorized lab builder.
3. Confirm no secrets/tokens exist in Dockerfile, ARG, labels, or build metadata.
4. Pick a test repository/tag name that cannot collide with production releases.
5. Plan registry retention/cleanup per policy.

### Build and Push

~~~bash
# Replace REGISTRY_HOST and repository with a destination you own.
docker buildx build \
  --platform linux/amd64 \
  --build-arg APP_VERSION=0.1.0 \
  --build-arg VCS_REF=lab-revision-A \
  --tag REGISTRY_HOST/lab/ci007-demo:0.1.0 \
  --label org.opencontainers.image.source=https://example.org/ci007-demo \
  --annotation "manifest:org.opencontainers.image.version=0.1.0" \
  --metadata-file publish-metadata.json \
  --push .
~~~

**Do not run verbatim:** `REGISTRY_HOST` is a placeholder. `manifest:` annotations require an output supporting manifest-level OCI metadata; if the exporter/registry rejects them, investigate the error rather than dropping the annotation and claiming compliance.

### Verify Artifact

~~~bash
docker buildx imagetools inspect REGISTRY_HOST/lab/ci007-demo:0.1.0
docker buildx imagetools inspect --raw REGISTRY_HOST/lab/ci007-demo:0.1.0

jq -r '."containerimage.digest"' publish-metadata.json
jq -r '."containerimage.descriptor".mediaType' publish-metadata.json
~~~

**Record:** Actual repository, published tag, top-level digest, media type, platform, observed labels/annotations, and CI/local build ID. If the registry cannot retrieve the artifact, **publishing is unverified**.

### Running the Exact Pushed Artifact

~~~bash
# Replace ACTUAL_DIGEST with the verified registry digest, never the image ID.
docker pull REGISTRY_HOST/lab/ci007-demo@sha256:ACTUAL_DIGEST
docker run --rm REGISTRY_HOST/lab/ci007-demo@sha256:ACTUAL_DIGEST
~~~

This suits a one-shot demo image only. Production servers require full port, resource, secret, and network controls.

## 46. Lab H — Safe Local Cleanup

Inspect before deleting:

~~~bash
docker image ls ci007-demo
docker image inspect --format '{{json .RepoTags}}' ci007-demo:0.1.0
docker image inspect --format '{{json .RepoTags}}' ci007-demo:0.1.1
~~~

If **you created** `ci007-demo:0.1.0` and `ci007-demo:0.1.1` for the lab, remove them explicitly:

~~~bash
docker image rm ci007-demo:0.1.0 ci007-demo:0.1.1
~~~

**Never run** `docker image prune -a` or `docker system prune --volumes`. If another container uses an image, deletion fails; do not force-remove it.

`build-metadata-a.json`, `build-metadata-b.json`, and `Dockerfile` reside inside the **learner-created lab directory**. Remove them only after verifying the directory is your isolated lab folder with no unrelated data and no remaining need for evidence.

If you published to a test registry, **do not assume deleting local tags removes the image from the registry**. Clean remote tags/artifacts per registry policy once certain no deployment/reference relies on them; keep the digest in reports if needed.

## 47. Case Study: `stable` Tag Overwritten Between Testing and Deployment

### Context

Pipeline A builds/pushes image digest X under tag `stable`, and tests pass. Before production deploys, pipeline B pushes image digest Y to the **same tag**.

Production:

~~~text
Expected tested artifact: repository@sha256:X
Actual resolution of stable: repository@sha256:Y
~~~

`X` and `Y` are symbolic labels here, not valid digests.

### Mistake

CI recorded "tested stable", yet the deploy manifest wrote `repository:stable`. Deployment **re-resolved the tag** and pulled Y, which pipeline A never approved.

### Fix

1. Build/test/push and record **X's real digest** in the release artifact.
2. Deploy `repository@digest-X` without re-resolving `stable`.
3. Enable registry immutable tag policies for immutable releases where supported.
4. Keep human-readable tags for operators while using digests as primary keys.
5. Audit tag mutation events and enforce CI concurrency/release approvals.

**Lesson:** Testing by tag without digest pinning fails to prevent cross-pipeline races.

## 48. Case Study: Two Images from the Same Git SHA Have Different Digests

A team rebuilds release `1.4.0` from the same Git commit a week later. Image labels match on `version` and `revision`, yet the new digest differs from before.

### Investigation Direction

- Compare base image digests, dependency versions, and package indexes.
- Compare Dockerfile frontend/BuildKit versions, exporters, and compression.
- Compare `created`, image config labels, `Entrypoint`/`Cmd`/`Env`.
- Compare OCI manifest/config/layer descriptors rather than tag strings alone.
- Check for new index-level attestations/annotations.
- Compare signed provenance/build records if present.

**Do not jump to "an attacker tampered with the artifact"** merely because digests differ. Equally, **do not ignore the difference**: non-reproducibility can stem from dependency updates or unauthorized tampering—gather evidence.

### Prevention

Pin base dependencies and build tools, control timestamps and dependency resolution, and verify bit-for-bit reproducibility where required.

## 49. Case Study: CI Writes Image ID into the Deploy Manifest

CI runs:

~~~bash
docker build -t api:1.4.0 .
docker image inspect --format '{{.Id}}' api:1.4.0
~~~

It grabs local image ID `sha256:CONFIG_DIGEST` and writes:

~~~text
registry.example.org/team/api@sha256:CONFIG_DIGEST
~~~

Deployment pull fails or targets the wrong object because registries normally require the published **manifest/index digest**, not the config digest.

### Fix

1. Push directly with Buildx, capturing `containerimage.digest` and media type.
2. Verify in the registry via `docker buildx imagetools inspect`.
3. Store `repository@sha256:ACTUAL_TOP_LEVEL_DIGEST`.
4. Record child platform manifest digests when node-level reconciliation is needed.
5. Never populate registry digests from `docker image inspect .Id`.

**Lesson:** Sharing the `sha256:` prefix does not give two identifiers the same semantics.

## 50. Case Study: Metadata Exists in Labels Yet Registry UI Displays Nothing

Buildx command:

~~~bash
docker buildx build \
  --label org.opencontainers.image.version=1.4.0 \
  --tag REGISTRY_HOST/team/api:1.4.0 \
  --push .
~~~

The Docker image config holds the label, yet the registry UI reads **OCI index annotations**, showing no version metadata in the expected panel.

### Fix

- Check whether the registry UI reads image **labels** or **index/manifest annotations**.
- Inspect config labels via `docker image inspect` after pulling.
- Inspect raw registry manifest/index for root/descriptor `annotations`.
- If index annotations are needed, configure Buildx `--annotation index:...` and ensure output actually produces an index.
- If using Metadata Action, configure `DOCKER_METADATA_ANNOTATIONS_LEVELS` per consumer.
- Never edit an index directly expecting its digest to remain unchanged.

**Lesson:** Placing metadata on the right **OCI object level** matters as much as getting key/value right.

## 51. Case Study: Multi-Platform Index Differs from Child Manifest

An image `api:2.0` is published for `linux/amd64` and `linux/arm64`. CI records the **index digest**, while an engineer inspecting an AMD64 node notes a different **manifest digest** and suspects tampering.

~~~text
Index digest:                 sha256:<INDEX>
  linux/amd64 manifest:       sha256:<AMD64>
  linux/arm64 manifest:       sha256:<ARM64>
~~~

These are three **distinct objects**, so their digest strings should not match. Docker/OCI runtimes select the matching platform manifest.

### Restoring Traceability

1. Verify the index digest at the top-level registry reference.
2. Check `manifests[].platform` and `manifests[].digest`.
3. Collect node platform, selected manifest, and runtime image config ID.
4. Record in deployment inventory: `index_digest`, `platform`, `platform_manifest_digest`.
5. Only if the child manifest is absent from the approved index is there a serious mismatch to investigate.

**Lesson:** Comparing digests is meaningful only when comparing **the same object type** within the same registry/artifact context.

## 52. Troubleshooting Table for Metadata and Image Digests

| Symptom | Possible Cause | Check / Fix |
| --- | --- | --- |
| CI has image tag yet `RepoDigests=[]` | Newly built locally, never pushed or mapped to a registry digest. | Buildx push, verify registry; never treat `.Id` as digest. |
| `docker image inspect .Id` differs from `imagetools inspect` | Config digest differs from manifest/index digest. | Compare matching OCI object types. |
| Published metadata `containerimage.digest` missing | Buildx/exporter/version/op did not emit field. | Check exit code, JSON fields, and registry inspect; never invent a value. |
| `buildx --metadata-file` fails | Parent directory missing or unwritable. | Create authorized output directory before build. |
| Build action outputs digest yet registry cannot find it | Pushed to wrong repo/registry, permissions, or artifact deleted. | Check full reference, registry auth, and repository. |
| Deploy by tag runs different image than tested | Tag overwritten/race or resolution drifted. | Pin tested digest in deployment manifest. |
| OCI `version` label empty | Build args/metadata action failed to pass value. | Inspect final labels; fail build/release gate. |
| `revision` label mismatches source | Wrong checkout/ref/build context; PR merge SHA vs. head. | Verify exact built commit and provenance. |
| Registry UI misses version despite image labels | UI reads OCI index annotations. | Inspect both labels and annotations; set right scopes. |
| `--annotation index:... --load` fails | Exporter/local image store cannot build or retain indexes. | Push to an OCI registry when authorized and verify. |
| Annotations present only on child manifests | Default annotation scope is manifest. | Use `index:` or `index,manifest:` where output supports it. |
| Digest changed after adding labels | Image config changed → config/manifest hash changed. | Inspect labels and OCI descriptors; expected behavior. |
| Rebuild from same commit yields different digest | Base, deps, timestamps, toolchain, compression. | Compare build inputs, config/layers/index, and provenance. |
| AMD64/ARM64 show different digests | Platform manifests are distinct objects. | Compare against matching child descriptor in index. |
| Index digest changed while child manifests match | Annotations/index descriptors/attestations changed. | Inspect raw index and media types. |
| Image copied to registry B gets digest different from A | Exporter/media type/OCI object converted. | Verify each registry separately; never copy hashes blindly. |
| Digest deploy fails on ARM64 | Digest points to AMD64-only manifest or index lacks ARM64. | Check platform matrix; publish index with needed variants. |
| GitOps manifest with `:stable` triggers unexpected rollout | Mutable tag, new node/re-pull. | Record `repository@digest` in manifest. |
| Pulling `repo@sha256:<Id>` fails | Used config digest as manifest digest. | Capture actual top-level registry digest. |
| GitHub Actions build cannot find Dockerfile | `context: .` is path context without checkout. | Omit `context` for default Git context, or check out first. |
| GitHub Actions build misses generated file | Default Git context excludes changes from prior job steps. | Check out + use path context, or pin build inputs. |
| Unexpected `latest` tag created | Metadata Action auto `flavor.latest`. | Set `flavor.latest=false` per release policy. |
| Tag collision, pipeline A/B overwrite each other | Concurrent pushes/unlocked release tags. | CI concurrency/release approvals/immutable tags. |
| Metadata contains credential URL | Source URL or labels populated from untrusted secret env. | Revoke token, handle incident, enforce policy/redaction. |
| Digest exists yet source unknown | Missing labels/provenance/release records. | Link source revision, CI run, attestations, and digest. |
| Digest matches yet image malicious | Digest proves bytes, not signer/builder identity. | Verify signatures/provenance and enforce security reviews. |

### Ordered Debug Workflow

1. **Which registry?** Full repository, tag, digest, permissions.
2. **Which object?** Config, manifest, index, or layer.
3. **Which platform?** AMD64/ARM64/OS and child manifest.
4. **Which source?** Git commit/ref, Dockerfile/build context, CI run.
5. **Where is metadata?** Config labels vs. manifest/index annotations.
6. **Was it published?** Buildx result, registry inspect, CI output.
7. **Was it deployed accurately?** Desired reference by digest vs. runtime-resolved artifact.
8. **What establishes trust?** Provenance, signatures, SBOM, policy, and audit trail.

## 53. Production Runbook: Tagging Metadata and Pinning Digests

### Preparation Phase

| Step | Required Evidence |
| --- | --- |
| 1. Select source | Reviewed commit/tag on approved branch. |
| 2. Select release version | Consistent version contract; tag unused improperly. |
| 3. Lock build inputs | Dockerfile, base images, dependency lockfiles, builder policy. |
| 4. Verify registry permissions | Repo namespace, publish/pull rights, secret handling. |
| 5. Lock OCI metadata schema | Version, revision, source, created, vendor/title where appropriate. |
| 6. Lock attestation policy | Where SBOM/provenance/signatures are produced and verified. |

### Build/Publish Phase

1. Check out/fetch the exact source commit with a controlled build context.
2. Run tests, static checks, and build policies for the workload.
3. Generate readable tags and valid OCI labels/annotations.
4. Build with BuildKit/Buildx; verify output metadata and no-secret policy.
5. Push image to an **authorized** registry, retaining release/candidate artifacts for rollback.
6. Capture actual digest from push/registry outputs; record media type and platform manifests.
7. Cross-check revision/version labels against build inputs; fail if empty/mismatched.
8. Where signing/attestation policy applies, verify provenance/signatures/SBOM against trust roots.

### Deployment and Post-Deploy Phase

1. Produce deployment reference `repository@digest` from the approved record.
2. Deploy to staging/canary then production per release gate.
3. Inspect runtime identity/selected platform and compare against desired digest.
4. Monitor SLOs, security advisories, and business metrics.
5. If rolling back, select the **previous release's digest** (not merely a mutable `previous` tag).
6. Retain release record, deployment timeline, approvals, and registry retention.

**A digest verified at build time does not prove deployment uses it later** if deploy still references a tag. Digest-based handoff is the critical seam between CI and CD.

## 54. Self-Check Questions

**Q1.** Is `api:1.4.0` a content-addressed reference or a mutable name?

*Hint:* A tag points to a manifest/index and is not automatically immutable unless the registry enforces a policy.

**Q2.** Which kind of digest does `docker image inspect .Id` return?

*Hint:* Image config digest / local image ID.

**Q3.** To pull the exact published OCI artifact from a registry, which reference should you use?

*Hint:* `repository@sha256:<actual top-level manifest/index digest>`.

**Q4.** Why can two images from the same source commit have different digests?

*Hint:* Build inputs, metadata timestamps, dependencies, platforms, toolchains, compression, or attestations.

**Q5.** Do identical version and revision labels prove two images are the same artifact?

*Hint:* No; compare artifact digests and provenance.

**Q6.** How do `org.opencontainers.image.version` and `org.opencontainers.image.revision` differ?

*Hint:* Software release version vs. source control revision.

**Q7.** Are OCI image config labels stored in the same place as OCI index annotations?

*Hint:* No. Config JSON differs from index/manifest JSON.

**Q8.** Using only `--annotation key=value` in Buildx places metadata where by default?

*Hint:* Manifest-level; specify `index:` to target the index root.

**Q9.** Why can `--annotation index:... --load` fail?

*Hint:* Docker exporter/image store may not produce or support an image index.

**Q10.** Is a Git SHA an OCI image digest?

*Hint:* No; commit identity and artifact content identity are separate.

**Q11.** Does a multi-platform index digest always equal the AMD64 manifest digest?

*Hint:* No. The index and each platform manifest are separate objects.

**Q12.** Can `containerimage.config.digest` in Buildx metadata be used directly as `repo@digest` in a registry?

*Hint:* Not automatically; capture the published manifest/index digest.

**Q13.** Does `--metadata-file` during a `--load` build prove the image was pushed?

*Hint:* No. Local output differs from registry publishing.

**Q14.** Does a digest by itself prove an image came from a trusted builder?

*Hint:* No. Verified provenance/signatures and trust policy are required.

**Q15.** Why never put an access token into `org.opencontainers.image.source`?

*Hint:* Labels/annotations are readable by anyone able to pull/inspect the image.

**Q16.** What does Metadata Action's `type=sha,format=long` do?

*Hint:* Generates a tag containing the full Git SHA; tags still do not replace digests.

**Q17.** When GitHub Build Push Action omits `context`, where does it fetch source from?

*Hint:* The workflow event's Git context; use checkout + path context when earlier steps generate build files.

**Q18.** Does the `latest` tag necessarily mean "newest safe version"?

*Hint:* No; it is merely an alias managed by whoever pushes.

**Q19.** What is required for a registry UI that reads index metadata to display it?

*Hint:* Attach index-level annotations and verify registry/media type/output.

**Q20.** Why record a separate digest for a registry mirror?

*Hint:* Registry copy/export operations can yield a top-level OCI object with different bytes or media types.

**Q21.** Do two deployments using the same top-level index digest necessarily run identical platform binaries?

*Hint:* No; the index may hold distinct child manifests for AMD64/ARM64.

**Q22.** After CI pushes and tests image X, why is deploying `:stable` still risky?

*Hint:* Another pipeline can overwrite the tag before CD pulls it.

**Q23.** Can a rebuild changing only `created` change the digest?

*Hint:* Yes. Metadata affects config/manifest/index contents.

**Q24.** Which identities should a minimal release record link?

*Hint:* Source revision, CI/build run, published repository/digest/media type/platform, deploy environment/owner.

## 55. Checklist for Metadata Tagging and Digest Identification in CI/CD

- [ ] CI verifies a trusted source revision/ref and actual build context.
- [ ] Versions follow a clear release policy; Git commits are never confused with product versions.
- [ ] Full Git revision is captured and verified against the built source.
- [ ] Production images carry `version`, `revision`, `source`, and `title` labels where appropriate.
- [ ] `created` timestamp is valid RFC 3339 or follows an explicit deterministic build policy.
- [ ] No credentials, secrets, private keys, or tokens appear in labels/annotations.
- [ ] Consistent convention exists for SemVer, SHA, and moving alias tags.
- [ ] Registry enforces tag immutability/retention for releases where supported.
- [ ] `.Id`/config digest is clearly distinguished from manifest/index digests.
- [ ] Buildx `--metadata-file` is parsed with a proper JSON parser rather than ad-hoc log scraping.
- [ ] Team understands the difference between `containerimage.digest` and `containerimage.config.digest`.
- [ ] Post-push digest is verified directly against the live target registry repository.
- [ ] Media type of the top-level descriptor is recorded when needed.
- [ ] Multi-platform images have their platforms/manifests lists verified.
- [ ] Where UIs/tools need index annotations, they are attached and verified at that scope.
- [ ] OCI labels are read from image config; annotations from raw manifest/index.
- [ ] Self-declared metadata is never mistaken for verified provenance/signatures.
- [ ] SBOM/provenance/signature verification runs per security policy.
- [ ] Push/pull is verified on every destination registry; mirror digests are never assumed identical.
- [ ] Publish credentials are least-privileged and never exposed to untrusted PR builds.
- [ ] GitHub Actions are pinned to reviewed versions/commit SHAs with audited workflow triggers.
- [ ] Unit/integration/security gates are present; example workflows are not treated as production-complete.
- [ ] If using Build Push Action's default Git context, team knows exactly which source is fetched.
- [ ] If using `context: .`, repo is checked out first with source/modified files verified.
- [ ] Privileged push tokens are withheld from steps testing untrusted source.
- [ ] Images are deployed using approved `repository@digest` references.
- [ ] Digest → child platform manifest mappings exist for runtime inventory if needed.
- [ ] Release records capture source commit, CI run ID, tags/digests, platform, owner, and environment.
- [ ] Rollbacks store and deploy old digests; registry preserves old artifacts through the rollback window.
- [ ] CD reconciles desired digests against actual artifacts running on nodes.
- [ ] Mutable tag changes, CI concurrency, and release approvals are monitored.
- [ ] Rebuilds from identical source producing different digests are investigated across base/deps/config/attestations.
- [ ] No attempts to mutate manifest annotations in place while expecting the old digest to hold.
- [ ] Local labs leave no registry artifacts; publish labs have explicit approval and cleanup.
- [ ] Never run `prune` or delete other users' images/volumes when cleaning experiments.

## 56. Summary

In Docker CI/CD, **tags, metadata, and digests play complementary roles**. Tags like `1.4.0` or `sha-...` help humans pick releases, yet can be repointed depending on registry policy. OCI labels/annotations describe version, source, revision, created time, vendor, and docs; they support auditing yet **remain self-declared values**.

**Digests are content identifiers of OCI objects.** Local image IDs/config digests differ from registry image manifest digests; for multi-platform images, the **image index digest** differs from each child platform manifest digest. To pin a deployment artifact, use `repository@sha256:<actual manifest or index digest>` captured and verified from the registry, never `docker image inspect .Id`.

The repeatable flow is: **verify source commit → generate version/revision metadata → build/test → push → capture actual registry digest → verify index/platforms/labels/annotations → save release record → deploy by digest → monitor and roll back by digest**. For higher assurance, layer verified build provenance, SBOMs, signatures, and policy gates.

**No single metadata field replaces the full trust chain.** Sound CI/CD preserves an unbroken link from source to the exact running artifact—easy for humans to trace, and hard to swap unintentionally.

## Official References

- [Docker Docs — Docker image annotations](https://docs.docker.com/build/metadata/annotations/): labels vs. annotations, `--annotation`, index/manifest/descriptor levels, and limitations.
- [Docker CLI — docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--label`, `--annotation`, `--metadata-file`, `--load`, `--push`, and output/exporter behavior.
- [Docker CLI — docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspecting registry manifest/index digests and raw JSON.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): image `Id`, `RepoTags`, `RepoDigests`, `Config.Labels`.
- [Docker Docs — Manage tags and labels with GitHub Actions](https://docs.docker.com/build/ci/github-actions/manage-tags-labels/): Docker Metadata Action, tag strategies, OCI labels/annotations, and level selection.
- [Docker Docs — Build and push with GitHub Actions](https://docs.docker.com/build/ci/github-actions/): build contexts, login, Buildx setup, and outputs.
- [Docker Metadata Action — README](https://github.com/docker/metadata-action): `type=sha`, `type=semver`, label/annotation outputs, and flavor options.
- [Docker Build Push Action — README](https://github.com/docker/build-push-action): digest output, context, build inputs, and attestations.
- [OCI Image Spec — Annotations](https://specs.opencontainers.org/image-spec/annotations/): `org.opencontainers.image.*` metadata keys and string values.
- [OCI Image Spec — Image Configuration](https://specs.opencontainers.org/image-spec/config/): image config JSON, labels, OS/arch, and runtime metadata.
- [OCI Image Spec — Image Manifest](https://specs.opencontainers.org/image-spec/manifest/): config/layer descriptors, manifest media types, and annotations.
- [OCI Image Spec — Image Index](https://specs.opencontainers.org/image-spec/image-index/): multi-platform manifests, platform descriptors, and annotations.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry API, tag/digest references, and artifact distribution.
- [Docker Docs — Image digests](https://docs.docker.com/dhi/core-concepts/digests/): content-addressed image references and differences from mutable tags.
- [Docker Docs — Build provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): build input evidence and trust considerations.
- [Docker Docs — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): component inventory bound to images.
- [Docker Docs — Reproducible builds](https://docs.docker.com/build/ci/github-actions/reproducible-builds/): controls for deterministic timestamps and reproducibility.
