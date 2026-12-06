# Verifying that a pushed image contains the intended content

A CI pipeline reports `docker push` succeeded for `registry.example.com/team/api:1.4.0`. Yet when servers pull that tag, the application runs code from the previous release. In another case, the registry has the right tag, but only contains the `linux/amd64` variant while production runs `linux/arm64`. Or the newly pushed image carries the right version label while the executable inside is still an old artifact.

Therefore, **"push succeeded" does not equal "the image in the registry has the intended release content."** You must distinguish the reference name, the manifest/index digest on the registry, platform variants, image configuration, actual file contents, and application execution capability.

This lesson belongs to the **Registry** chapter of the Docker module and focuses on building a **post-push verification** workflow using Docker CLI, Buildx, digests, and content checks. This knowledge connects Dockerfile/BuildKit/Buildx, image layers, CI/CD, supply chain security, and deployment troubleshooting.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **tag**, **image ID / config digest**, **manifest digest**, **image index digest**, and the checksum of a tar archive.
2. Verify that an image actually exists on the **target registry** using `docker buildx imagetools inspect`, rather than checking only `docker image ls` on the build host.
3. Cross-check the digest returned during push against the digest currently served by the registry; detect reassigned tags or pipelines targeting the wrong repository.
4. Inspect multi-platform images to confirm required variants like `linux/amd64` and `linux/arm64`, distinguishing the index from per-platform manifests.
5. Pull by **immutable digest**, verify metadata and actual files, and run smoke tests on appropriate platforms.
6. Use OCI image labels, revisions, SBOMs, provenance, and signatures as **complementary layers of evidence**, without treating a single label as cryptographic proof.
7. Build a CI image verification checklist prior to deployment or promotion to production.

## 1. What does "the right image" mean?

There are multiple verification levels, each answering a different question:

| Level | Verification question | Appropriate evidence |
| --- | --- | --- |
| **Right target** | Was the image pushed to the right registry host, repository, and tag? | Full reference, push output, direct registry query |
| **Right artifact** | Is the registry serving the exact manifest/index that was released? | **Digest** recorded after push, compared with digest queried from registry |
| **Right platforms** | Are variants present for every target OS/CPU? | Image index/manifest list, platforms, and per-platform manifest digests |
| **Right configuration** | Are startup commands, labels, user, ENV, and entrypoint right? | Image config after pull/inspect |
| **Right contents** | Are binaries, static assets, version files, and dependencies the expected build? | Hash/artifact checks, smoke tests, integration tests |
| **Right origin and policy** | Was the image built by a trusted pipeline, tested, and signed/verified? | Provenance/attestations, signatures, SBOM, policy, and test results |

**No single command replaces all of these levels.** A digest pinpoints the exact bytes referenced by a manifest/index; it does not by itself prove the application code came from the right commit, is benign, or works at runtime.

A sound workflow defines the **expected identity** before pushing, reads the **observed identity** from the registry after pushing, and proves they match.

```mermaid
flowchart TD
    S["Commit + lockfile + Dockerfile + CI inputs"] --> B["BuildKit/Buildx build"]
    B --> I["Resulting image"]
    I --> P["Push to registry"]
    P --> D["Record published digest"]
    D --> Q["Query registry via imagetools inspect"]
    Q --> C{"Digest & platforms match?"}
    C -->|"No"| X["Block promotion and investigate"]
    C -->|"Yes"| R["Pull by digest"]
    R --> V["Inspect labels / files / smoke test"]
    V --> T{"Meets content criteria?"}
    T -->|"No"| X
    T -->|"Yes"| A["Approve release by digest"]
```

## 2. Tag, manifest digest, and image ID are three different things

An image reference typically looks like:

```text
registry.example.com/team/api:1.4.0
|------------------| |------| |-----|
      registry       repository  tag
```

A tag helps humans choose a version, yet **tags can usually be reassigned** unless locked by registry/policy. The same `api:1.4.0` today and tomorrow can point to two different manifests if someone pushes to that tag again.

Reference by digest:

```text
registry.example.com/team/api@sha256:<actual-digest>
```

Here the digest (usually SHA-256) identifies the content of the **manifest or index** returned by the registry. When Docker pulls by this reference, artifact selection is anchored to the digest rather than a movable tag.

### Easily confused digests

| Type | What does it hash? | Tool/source for observation |
| --- | --- | --- |
| **Image ID / config digest** | Content of **image configuration JSON** | `docker image inspect --format '{{.Id}}'` |
| **Manifest digest** | Manifest JSON for a single image/variant, referencing config and layers | Registry, `docker buildx imagetools inspect`, or raw manifest content |
| **Image index digest** | Index/manifest list JSON pointing to multiple platform manifests or related artifacts | Registry, `docker buildx imagetools inspect` |
| **Layer digest** | Blob content of a layer referenced in the manifest | Manifest/registry |
| **Tar archive checksum** | Bytes of an archive stored/transferred out-of-band | E.g., `sha256sum image.tar` |

These digests **must not be compared directly as though they hash the same object**. Typically:

```text
docker image inspect .Id
    != manifest digest on registry
    != multi-platform index digest
```

This is not a sign of a bad image. For a multi-platform image, one **index digest** represents the whole set of manifests, whereas `docker image inspect` typically displays the **config digest of a single variant in the local image store**.

### Why must `RepoDigests` also be interpreted carefully?

The command:

```bash
docker image inspect IMAGE \
  --format '{{json .RepoDigests}}'
```

may show `repository@digest` references associated with the image in the local image store. However, results can be empty or differ depending on how the image was built, tagged, pulled, pushed, the platform, and the image store implementation.

**Never treat `.RepoDigests` as the sole proof of what a tag currently points to on the registry.** To know which digest the registry serves right now, query the registry directly with a manifest-aware tool such as `docker buildx imagetools inspect`.

## 3. Before pushing: define expected outputs precisely

To have a comparison baseline, the pipeline should explicitly know:

- Target registry and repository, e.g., `registry.example.com/team/api`.
- Release version or tag, e.g., `1.4.0`.
- Approved commit/source revision, dependency lockfile, Dockerfile, and build arguments.
- Required platforms, e.g., `linux/amd64` and `linux/arm64`.
- Startup command, port, user, non-sensitive environment variables, and artifact locations.
- Mandatory tests, scan results, signatures, or provenance per policy.

OCI labels can be added to aid traceability:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG APP_VERSION=1.4.0
ARG SOURCE_REVISION=lab-revision-001

LABEL org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${SOURCE_REVISION}" \
      org.opencontainers.image.title="api-example"

RUN mkdir -p /app \
    && printf 'version=%s\nrevision=%s\n' \
       "$APP_VERSION" "$SOURCE_REVISION" > /app/build-info.txt

CMD ["cat", "/app/build-info.txt"]
```

`org.opencontainers.image.version` and `org.opencontainers.image.revision` are **build-supplied metadata**, not cryptographic signatures. If a pipeline passes the wrong revision or someone with build permissions spoofs a label, the label will still look valid.

In a real build, CI should derive the revision from the checked-out commit and record the link between commit, image digest, build run, and test results. Never let a deployer type an arbitrary revision and treat it as verified.

### Do not use the `latest` tag as version proof

`latest` is merely an ordinary tag name—not necessarily the newest build chronologically or the latest tested build. Even semantic version tags can be overwritten if the registry permits.

For controlled releases, **record the actual digest** after pushing and deploy by digest, or combine immutable tag policies with digest verification.

## 4. After pushing: query the registry directly

Suppose you have registry access and have pushed the image:

```bash
docker push registry.example.com/team/api:1.4.0
```

Push output typically shows the digest of the published artifact, such as:

```text
1.4.0: digest: sha256:<actual-digest> size: ...
```

**Record the digest returned by the push/build command** in the release record. Never rely on a "pushed successfully" message without identifying the exact artifact.

### 4.1. Inspecting the manifest/index from the registry

Primary command:

```bash
docker buildx imagetools inspect \
  registry.example.com/team/api:1.4.0
```

This queries the image reference on the registry; output typically displays **Name**, **MediaType**, **Digest**, and platforms if the reference points to an index.

Abbreviated illustrative output:

```text
Name:      registry.example.com/team/api:1.4.0
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:<index-digest>
Manifests:
  Name:     registry.example.com/team/api@sha256:<amd64-digest>
  Platform: linux/amd64
  Name:     registry.example.com/team/api@sha256:<arm64-digest>
  Platform: linux/arm64
```

For a single-platform image, the registry may return an **image manifest** directly instead of an index. For multi-platform images, the top-level digest is the **index digest**, while each platform has its own manifest digest.

Verify:

1. The reference has the **right hostname/repository/tag**.
2. The digest returned by the registry **matches the recorded digest** at the same manifest/index level.
3. All target deployment platforms **are present with exact OS/architecture/variant**.
4. Auxiliary entries, if present, are not mistaken for runnable application platforms.

### 4.2. Viewing raw JSON when needed

```bash
docker buildx imagetools inspect --raw \
  registry.example.com/team/api:1.4.0
```

Output is the manifest or index JSON served by the registry, containing fields such as `schemaVersion`, `mediaType`, and `manifests` for an index. For a single-platform manifest, JSON normally contains `config` and `layers` instead of a multi-platform `manifests` array.

**Do not count index entries assuming each represents a runnable application architecture.** Buildx can attach provenance/SBOM attestations or auxiliary manifests, sometimes appearing with platform `unknown/unknown`. These are not runnable Linux variants.

### 4.3. Same image, different media type digest?

Registries and tools may work with Docker manifest format or OCI manifest/index format. Digests are computed over the bytes of the manifest/index object; format conversions or reserialization can alter the digest even when filesystem layers are identical.

Hence comparisons must match **object level and observed format**, ideally taken from metadata served by the registry after push. Never compare a host config digest against a registry index digest and conclude the image was altered.

## 5. Multi-platform Buildx: verify every variant

Example building and pushing two platforms:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.4.0 \
  --push .
```

This syntax is illustrative: run only with a real registry, push permissions, a builder supporting both platforms, and a Dockerfile capable of building the corresponding artifacts.

A multi-platform tag typically points to an **image index**:

```mermaid
flowchart TD
    T["registry.example.com/team/api:1.4.0"] --> IX["OCI index / Docker manifest list"]
    IX --> M1["linux/amd64 manifest"]
    IX --> M2["linux/arm64 manifest"]
    IX -.-> AT["Attestation / auxiliary metadata (if any)"]
    M1 --> C1["AMD64 config + layers"]
    M2 --> C2["ARM64 config + layers"]
```

When an AMD64 production host pulls this reference, the client/daemon selects the `linux/amd64` image. An ARM64 host selects the ARM64 variant. Both variants can contain **different binaries and layers** while sharing one release tag.

### Specific checklist for image indexes

| Check | Why is it important? |
| --- | --- |
| Index digest matches release record | Avoids running a reassigned tag |
| Contains exact `linux/amd64`, `linux/arm64` | Avoids missing-manifest errors during pull |
| Per-platform manifest digests recorded | Enables tracing/inspecting each variant separately |
| Binary actually matches the platform | An ARM64 manifest label does not turn an AMD64 binary into ARM64 |
| Base image and native dependencies match OS/CPU | Avoids `exec format error`, missing loaders, or missing libraries |
| Tests, scans, and provenance per variant | Packages and binaries can differ across variants |

Use `docker buildx imagetools inspect` to check the index/manifests from the registry. Afterward, **pull and test** at least the variants required by your release environments.

## 6. Pulling by digest: verifying what will actually be deployed

Tags can move. To prevent "CI tested one image, production pulled another," use the recorded digest:

```bash
docker pull \
  registry.example.com/team/api@sha256:<release-digest>
```

Replace `<release-digest>` with the **full real hex digest**. If it is a multi-platform index digest, Docker normally selects the manifest matching the requested/daemon-supported platform within that index.

You can specify an explicit platform:

```bash
docker pull --platform linux/amd64 \
  registry.example.com/team/api@sha256:<index-digest>
```

Here `--platform` chooses the appropriate variant **inside the pinned index**; it does not turn an ARM64 executable into AMD64. If the digest belongs to a **single-platform manifest**, `--platform` cannot synthesize a missing variant.

### When to use `tag@digest`?

Docker supports references like:

```text
registry.example.com/team/api:1.4.0@sha256:<digest>
```

Here the digest determines which content is fetched; the tag helps human readers recognize the release. Be sure the digest comes from the exact repository/manifest; never pair one version's tag with another version's digest and undermine traceability.

In deployment manifests, specifying digest-based references instead of bare tags reduces the risk of a tag changing between **verification time** and **deployment time**.

### Why is running `docker pull TAG` alone not enough?

`docker pull TAG` pulls whatever the registry serves for that tag at pull time. It does not prove that reference matches the image previously tested by the pipeline.

When you know the expected digest, **verify the remote digest first**, then **pull by digest**, and then verify contents/behavior. This is critical to preventing race conditions and tag mutations.

## 7. Inspecting image configuration and app contents after pull

A matching manifest/digest only answers "this is the exact pinned artifact," without confirming application-level criteria. On an image pulled by digest, inspect:

```bash
docker image inspect IMAGE_REFERENCE \
  --format 'image_id={{.Id}} os={{.Os}} arch={{.Architecture}}'

docker image inspect IMAGE_REFERENCE \
  --format '{{json .Config.Labels}}'

docker image inspect IMAGE_REFERENCE \
  --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'

docker image inspect IMAGE_REFERENCE \
  --format 'user={{.Config.User}} workdir={{.Config.WorkingDir}}'
```

Replace `IMAGE_REFERENCE` with the confirmed digest reference or a local tag proven to point to that artifact.

Fields to review:

| Property | Meaning | Note |
| --- | --- | --- |
| `.Id` | Local variant's image config digest | Not the remote index digest |
| `.Os`, `.Architecture` | Platform of the local image variant | Not sufficient proof that binaries inside match the arch |
| `.Config.Labels` | Revision, version, source, build metadata | Values could be misdeclared at build time |
| `.Config.Entrypoint`/`Cmd` | Default startup command | Can be overridden at runtime |
| `.Config.User` | Default UID/username | Check file permissions and mounts |
| `.Config.Env` | Default environment variables | Could contain sensitive config if image was built improperly |
| `.RootFS.Layers` | Layers in the local image | Does not replace verifying actual runtime content |

### Smoke test after pull

Suppose the image has a default command printing its version:

```bash
docker run --rm IMAGE_REFERENCE
```

Then inspect a specific file:

```bash
docker run --rm --entrypoint /bin/sh IMAGE_REFERENCE \
  -c 'cat /app/build-info.txt && test -s /app/build-info.txt'
```

This assumes the image contains `/bin/sh` and that file. For distroless or `scratch` images, do not assume a shell exists; use an entrypoint supporting `--version`, test during build stages, or use appropriate artifact analysis methods.

**Never run untrusted images in environments with access to real secrets, host networking, the Docker socket, or important volumes.** Runtime verification should run in an isolated environment with least privilege and proper resource limits.

### Hashing files inside the image

When you have an **expected hash** for an artifact from the pipeline, compare it against bytes inside the pulled image:

```bash
docker run --rm --entrypoint sha256sum IMAGE_REFERENCE \
  /app/my-binary
```

Prerequisite: the image includes `sha256sum` and the exact file path. Otherwise, verify the artifact in a build stage or separate inspection environment. Never inspect just a filename or label and conclude the binary is right; **artifact hashes and functional tests** provide stronger content evidence.

## 8. Hands-on: build, push, and verify through a loopback registry

This lab uses a **loopback-only** registry to simulate a release workflow without needing a real registry account. Requires Docker Engine or Docker Desktop running Linux containers, the Buildx plugin, and permission to pull `registry:2` and `alpine:3.21`.

**Safety scope:** the lab registry has no auth/TLS; use only on a personal machine or isolated lab environment, never on public networks. Remote Docker daemons interpret `localhost` differently: the commands below assume Docker CLI and daemon can access the registry at `localhost:5000` compatibly. If your daemon/Buildx rejects loopback HTTP registries in its current configuration, use an authorized HTTPS registry rather than relaxing production trust settings.

### Step 1 – Start the test registry

```bash
docker run -d \
  --name registry-verify-lab \
  -p 127.0.0.1:5000:5000 \
  registry:2

docker ps --filter name=registry-verify-lab
```

The registry runs at `localhost:5000` on the Docker daemon's host per the published port above. Create it only if no container or service already uses port 5000; never delete conflicting resources belonging to another project.

### Step 2 – Create a Dockerfile with verifiable content

Create a separate lab directory and add `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG APP_VERSION=1.0.0
ARG SOURCE_REVISION=lab-revision-001

LABEL org.opencontainers.image.version="$APP_VERSION" \
      org.opencontainers.image.revision="$SOURCE_REVISION"

RUN mkdir -p /app \
    && printf 'version=%s\nrevision=%s\n' \
       "$APP_VERSION" "$SOURCE_REVISION" > /app/build-info.txt

CMD ["cat", "/app/build-info.txt"]
```

This build simply creates a text file with explicit content. In production, revisions must come from the tested commit, not an illustrative string.

### Step 3 – Build and verify before pushing

In Bash/WSL, inside the directory containing the Dockerfile:

```bash
REF=localhost:5000/verify-demo:1.0.0

docker build \
  --build-arg APP_VERSION=1.0.0 \
  --build-arg SOURCE_REVISION=lab-revision-001 \
  -t "$REF" .

docker image inspect "$REF" \
  --format 'id={{.Id}} labels={{json .Config.Labels}}'

docker run --rm "$REF"
```

Expected output:

```text
version=1.0.0
revision=lab-revision-001
```

**Note:** this `docker run` runs the **newly built local image**; it does not yet prove the registry received the image.

### Step 4 – Push and record the digest

```bash
docker push "$REF"
```

Read the `digest: sha256:...` line from the output and save it in your lab notes. A real release pipeline should record the reference, digest, commit, and test results into protected release metadata.

If push fails because the HTTP registry is disallowed by the daemon/builder, review your configuration and allowed network scope. Never alter authentication/TLS settings on a production Docker Engine to run this lab.

### Step 5 – Query the registry and compare digests

```bash
docker buildx imagetools inspect "$REF"
docker buildx imagetools inspect --raw "$REF"
```

Read the `Digest` field at the manifest/index level and compare it with the digest recorded in Step 4. This lab registry receives a **single-platform image**, so the response is expected to be a direct image manifest rather than a two-platform index.

**Do not compare `.Id` from `docker image inspect` with the manifest digest.** They represent two different objects.

### Step 6 – Pull by real digest and verify contents

Replace the placeholder below with the actual digest retrieved from the registry:

```bash
REMOTE_DIGEST=sha256:PASTE_ACTUAL_FULL_HEX_DIGEST
PINNED="localhost:5000/verify-demo@${REMOTE_DIGEST}"

docker pull "$PINNED"
docker image inspect "$PINNED" \
  --format 'id={{.Id}} labels={{json .Config.Labels}}'

docker run --rm "$PINNED"
docker run --rm --entrypoint sha256sum "$PINNED" /app/build-info.txt
```

The file is expected to contain:

```text
version=1.0.0
revision=lab-revision-001
```

Compare the file hash against expected bytes in Bash/WSL:

```bash
printf 'version=1.0.0\nrevision=lab-revision-001\n' | sha256sum
```

The hash from `printf` and the hash of `/app/build-info.txt` inside the container **must match** when the file has exact contents. In PowerShell, byte generation or line endings may differ; use comparison tools respecting encoding and newlines.

**Lab limitation:** because the same Docker daemon is used, some layers already exist locally after build; pulling by digest still resolves the requested manifest, though it does not fully simulate a brand-new receiving machine. For true end-to-end release testing, pull by digest on an independent Docker context/host and inspect the artifact there.

### Step 7 – Intentionally reassign the tag to observe the risk

Perform this only in the **lab registry** and on the test tag `verify-demo:1.0.0`, never on a real release repository.

```bash
docker build \
  --build-arg APP_VERSION=1.0.0 \
  --build-arg SOURCE_REVISION=lab-revision-002 \
  -t "$REF" .

docker push "$REF"
docker buildx imagetools inspect "$REF"
```

Now the tag is the same as before, yet `build-info.txt` changed to revision `lab-revision-002`, so the manifest digest returned by the registry is expected to **differ** from Step 4.

Retry the `$PINNED` reference recorded in Step 6:

```bash
docker run --rm "$PINNED"
```

If the old manifest and blobs are still retained by the registry/local store, the image pinned to the old digest shows the old revision, while the tag points to the new revision. **Never assume a registry retains old manifests indefinitely**: garbage collection/retention can remove unreferenced artifacts; keep policies protecting digest-pinned releases.

Lesson: even a tag that looks like a fixed version can move. **Digests are the reliable identifiers for anchoring deployments to specific artifacts**, though you must still manage registry availability and retention.

### Step 8 – Clean up only lab resources

When finished and the test registry is no longer needed:

```bash
docker rm -f registry-verify-lab
```

This removes the **test registry container**, and registry data stored in the container's writable layer may be lost. If `registry:2` created or used a separate volume, removing the container does not necessarily remove the volume; inspect and clean up per lab environment policy. Never run this command on a production registry.

The `localhost:5000/verify-demo` images/tags in the Docker daemon are also managed separately. Delete only the test tags/images once certain no other container uses them; never run `docker system prune -a` on a shared machine merely to finish a lesson.

## 9. Verifying digests in CI/CD without mid-flight tag mutation

A trustworthy release pipeline does not push a tag and immediately deploy by tag. The workflow can be structured as:

```mermaid
flowchart TD
    A["CI checks out locked commit"] --> B["Build and test artifact"]
    B --> C["Buildx push to exact repository"]
    C --> D["Capture digest from build/push output"]
    D --> E["Query registry by tag"]
    E --> F{"Digest matches pushed digest?"}
    F -->|"No"| X["Block release; suspect tag mutation or wrong push"]
    F -->|"Yes"| G["Re-query/pull by digest"]
    G --> H["Check platforms + labels + binary/tests"]
    H --> I{"Tests pass?"}
    I -->|"No"| X
    I -->|"Yes"| J["Record immutable release ref"]
    J --> K["Deploy repository@digest"]
```

Conceptual CLI pattern:

```bash
# Use the exact registry/repository/tag configured by CI.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.4.0 \
  --push .

# Query the registry after pushing.
docker buildx imagetools inspect \
  registry.example.com/team/api:1.4.0

# Inspect the image pinned by real digest in the verification environment.
docker pull \
  registry.example.com/team/api@sha256:<release-digest>
```

These commands are a workflow skeleton; CI must genuinely **capture and compare digests**, not merely print output and let the job pass. If digests differ, fail the job and investigate. Once the exact digest is captured, downstream steps (scanning, signing, deployment) should use **that same digest reference** instead of falling back to a bare tag and accidentally picking up another artifact.

### Avoiding registry mix-ups from context/credentials

A single machine may be logged in to multiple registries and use different Docker contexts. A local image named `api:1.4.0` is not equivalent to `registry.example.com/team/api:1.4.0`.

Inspect:

```bash
docker context show
docker image ls
docker image inspect registry.example.com/team/api:1.4.0 \
  --format '{{.Id}}'
```

These local commands help spot mix-ups, yet **do not replace querying the registry**. When a tag/repository is wrong, `docker push` can push somewhere unintended if the account has permission. Keep full repositories/references in release variables and safe logs.

## 10. Verifying an image does not equal verifying a signature

There are three distinct concerns:

**Content integrity.** Digests ensure referenced manifests/blobs are hash-bound. Once an image is pinned and checked by digest, tag mutation cannot silently swap the content of that reference.

**Origin (authenticity/provenance).** Who built and pushed the image? Which source code, tools, and dependencies participated? A digest **does not answer this**. Digital signatures, provenance/attestations, and pipeline access controls provide complementary evidence when verified against a proper trust policy.

**Suitability / freedom from vulnerabilities.** Even an image with a valid signature can contain CVEs, dangerous configurations, or flawed application logic. Scanning, testing, reviews, and independent release policies are still required.

### OCI labels are not signatures

Example:

```dockerfile
LABEL org.opencontainers.image.revision="abc123"
LABEL org.opencontainers.image.source="https://example.org/team/api"
```

These labels aid traceability, yet are supplied by whoever created the image. Anyone who builds an image can put fake commit or repository labels on it. **Never use labels as cryptographic proof of authenticity.**

### SBOM, provenance, and signatures

With BuildKit/Buildx, depending on configuration and version, builds can emit **SBOMs** (listing software components), **provenance attestations** (build process metadata), and other verification data. These can be attached to the OCI index/artifact and create extra entries in the manifest.

In a security workflow:

1. Record the image/index digest.
2. Collect SBOM, provenance, and signatures **bound to that exact digest**.
3. Verify signatures against organization-trusted identities/trust roots.
4. Evaluate policies on source, builder, dependencies, test results, and vulnerabilities.
5. Deploy the exact approved digest.

Never merely toggle an attestation flag and assume the image is verified; **evidence must be verified**, not just generated.

## 11. Registry API: understanding `Docker-Content-Digest` and auth challenges

Registries implementing Docker Registry HTTP API V2 / OCI Distribution can return a `Docker-Content-Digest` header when clients query manifests. This concept explains how Buildx determines digests from a registry.

An illustrative HTTP request:

```http
HEAD /v2/team/api/manifests/1.4.0 HTTP/1.1
Host: registry.example.com
Accept: application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json
Authorization: Bearer <valid-token>
```

If authorized and supported by the registry, the response may contain:

```http
Docker-Content-Digest: sha256:<returned-digest>
Content-Type: application/vnd.oci.image.index.v1+json
```

This is a **protocol example**, not a command to run in the lab. The registry may return `401 Unauthorized` first to request a token; some proxies/registries exhibit specific behaviors and permissions. The `Accept` header matters too, because the digest must be interpreted for the **media type requested by the client**.

To avoid manually handling token auth and format differences, most Docker workflows should prefer:

```bash
docker buildx imagetools inspect REGISTRY/REPOSITORY:TAG
```

Only talk to the API directly when building specialized verification or automation systems and after understanding auth challenges, TLS, manifest access rights, pagination, and registry behavior.

## 12. Troubleshooting: push succeeded yet the image is "wrong"

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| `docker image ls` shows new tag, registry lacks it | Built without pushing, or pushed to wrong repository | Check push logs, `docker buildx imagetools inspect` with exact reference |
| `imagetools inspect` reports not found | Wrong hostname/repository/tag, not pushed, missing pull rights, or registry error | Check full reference, login, TLS, repository permissions |
| Tag returns a different digest than CI recorded | Tag overwritten, pipeline pushed wrong repo, or manifest/format conversion | Compare release record and media type; pin original digest to investigate |
| `docker image inspect .Id` differs from remote `Digest` | Comparing config digest with manifest/index digest | Compare at the same object level; do not confuse IDs |
| Tag exists in registry, ARM64 pull fails | Index lacks `linux/arm64` or incompatible base/manifest | `imagetools inspect`, verify platform list |
| Image says `linux/arm64`, container gives `exec format error` | Binary inside is wrong architecture or host lacks support | Check binary, cross-compilation, smoke test target |
| Revision label is right, app runs old code | Build layer/artifact improperly reused, wrong build code, or manual label | Hash binary/files, check source revision, cache, and CI artifacts |
| Pull by digest says `manifest unknown` | Wrong digest/repository, manifest removed by retention/GC, or not yet replicated | Check if manifest remains on registry and release retention policy |
| Pull by tag still yields old version | Tag pushed elsewhere, cached/mirror endpoint, container not recreated, or pinned to other digest | Query canonical registry, context, deployment reference, rollout |
| Signature valid, scan fails | Signature confirms origin, does not guarantee CVE-free contents | Read scan report and dependency update policies |
| `--load` fails on multi-platform | Image store/exporter lacks requested multi-platform support | Use `--push` to registry then inspect image index |
| Querying registry gives x509 or `401` | CA/TLS or credential/token mismatch | Check certificates, auth, pull rights, network, and proxy |

### Fast investigation workflow

```mermaid
flowchart TD
    A["Wrong image deployed"] --> B["Record exact running reference"]
    B --> C["Query registry: imagetools inspect"]
    C --> D{"Remote digest matches release record?"}
    D -->|"No"| E["Check push target, tag mutation, race"]
    D -->|"Yes"| F["Inspect index and platforms"]
    F --> G{"Right platforms?"}
    G -->|"No"| H["Inspect Buildx --platform and target binaries"]
    G -->|"Yes"| I["Pull by digest in test environment"]
    I --> J["Inspect labels/config + artifact hashes"]
    J --> K["Smoke/integration test"]
    K --> L{"Correct behavior?"}
    L -->|"No"| M["Investigate Dockerfile, cache, CI build inputs"]
    L -->|"Yes"| N["Check runtime rollout/config/secrets/data"]
```

If the digest matches yet the application still behaves unexpectedly, **do not keep pushing repeatedly to the same tag without capturing evidence**. Pin down the approved commit, binaries, file contents, and runtime configuration; the bug could be in the pre-push build or in post-pull deployment config.

## 13. Pre-promotion image verification checklist

You can use the following checklist for a release:

| Step | Pass criteria |
| --- | --- |
| 1. Define release inputs | Source revision, Dockerfile, dependency lock, and version recorded |
| 2. Run build/tests | Pipeline build succeeds, mandatory tests pass |
| 3. Record exact reference | Registry, repository, and release tag are exact |
| 4. Record push digest | Manifest/index digest captured in release metadata |
| 5. Re-query registry | Remote digest matches expected digest at the same object level |
| 6. Verify platforms | All target platforms present; attestations not mistaken for runtimes |
| 7. Pull by digest | Use immutable image reference instead of bare tag |
| 8. Inspect artifact | Labels/revision, file or binary hashes, and config match inputs |
| 9. Runtime test | Smoke/integration test on right architecture, user, and runtime assumptions |
| 10. Verify supply chain | Signatures/provenance/SBOM and scans satisfy policy if required |
| 11. Record release | Save digest, build run, commit, verification results, approver/gate |
| 12. Deploy | Deployment manifest references the exact approved digest |

In multi-service environments (Docker Compose, Kubernetes, or other orchestrators), keep a release manifest mapping **each service → image digest** and its corresponding deployment config. This makes rolling back to exact images straightforward instead of guessing what a mutable tag used to point to.

## 14. Common misconceptions

| Claim | True or false? | Explanation |
| --- | --- | --- |
| "`docker push` succeeding verifies the image matches the commit." | **False** | Push does not prove source/build artifacts are right |
| "`docker image ls` proves the registry holds the image." | **False** | That is a local listing |
| "Image ID and registry manifest digest are always equal." | **False** | Config digests and manifest digests hash different objects |
| "Tag `1.4.0` cannot be overwritten." | **False** unless registry locks tags | Immutability policy depends on the registry |
| "Pulling by digest reduces tag mutation risk." | **True** | Reference is anchored to a manifest/index object |
| "Same multi-platform tag means all hosts run the exact same binary." | **False** | Each platform can use different layers/binaries |
| "`--platform linux/arm64` converts an AMD64 binary inside an image." | **False** | Build pipeline must create artifacts for the target |
| "A revision label is enough proof of source origin." | **False** | Labels can be misapplied or forged |
| "A valid signature means the image has no CVEs." | **False** | Signatures do not replace scanning/testing |
| "Empty `.RepoDigests` means push definitely failed." | **False** | Local metadata depends on how images are managed |
| "A manifest with platform `unknown/unknown` is always a broken image." | **False** | It may be an attestation/auxiliary metadata descriptor |
| "A recorded digest guarantees the registry keeps the image forever." | **False** | Retention/garbage collection must still be managed |

## 15. Questions and exercises

**Exercise 1 – Wrong digest type.** `docker image inspect` on the build host returns `.Id=sha256:A`, while `docker buildx imagetools inspect` from the registry returns `Digest=sha256:B`. Can you conclude the push failed? Which object does each value hash?

**Exercise 2 – Overwritten tag.** CI pushes `team/api:2.0.0` and records digest D1. An hour later, querying the registry for the same tag returns digest D2. What will you do before permitting rollout? How can you deploy the exact D1 artifact if it still exists?

**Exercise 3 – Two architectures.** An index contains `linux/amd64` and `linux/arm64`, yet the ARM64 image crashes on startup. List three checks beyond inspecting the platform list.

**Exercise 4 – Labels vs. contents.** An image has `org.opencontainers.image.revision=abc123` matching the release commit, yet the binary reports an old version. Why are labels insufficient evidence? What should you compare?

**Exercise 5 – Lab registry.** You build, push, and query `localhost:5000/verify-demo:1.0.0`. Write the command sequence to capture the remote digest, pull by digest, read `/app/build-info.txt`, and compare against the expected hash.

**Exercise 6 – Multi-platform image post-push.** `docker image inspect` shows only one AMD64 variant, while `imagetools inspect` shows an index with AMD64 and ARM64. Why can both outputs be right?

**Exercise 7 – Security.** Distinguish the roles of digest, digital signature, provenance attestation, SBOM, and vulnerability scanning. Why shouldn't one replace all the others?

**Exercise 8 – Storage.** A deployment references an image by digest, yet registry GC deletes that manifest. What happens when a new node needs to pull? What operational policy prevents this failure?

### Guided answers

1. No. `.Id` is normally the config digest; remote `Digest` is the manifest or index digest. Only compare digests of the same type and object.
2. Block tag-based rollout; investigate overwrite and push rights. If the registry still holds manifest D1, pull/deploy via `repository@sha256:D1` after re-verifying contents and policy.
3. Check binary architecture, dynamic loader/native dependencies, runtime base/user/permissions, smoke test on an ARM64 host, and pipeline artifact source.
4. Labels are builder-supplied and can be wrong. Check binary hashes, file contents, build inputs/provenance, and tests on the published application.
5. Use `docker push`, `docker buildx imagetools inspect` to capture the digest, `docker pull repository@sha256:...`, `docker run --rm ...`, and `sha256sum` per the lab example.
6. The local image store may contain only one variant, whereas the registry holds an image index pointing to multiple platform manifests.
7. Digest identifies artifact bytes; signature verifies signer/key under trust policy; provenance describes the build; SBOM lists components; scan assesses vulnerability risk. They complement, not replace, one another.
8. New nodes may fail to pull the pinned artifact; maintain a retention policy for release digests, verify pullability and rollback capability, and manage registry lifecycle.

## Conclusion

**Right tag does not equal right image.** To verify a pushed image has the intended content, define criteria before building, record the manifest/index digest published, query the registry directly via `docker buildx imagetools inspect`, verify all architecture variants, and pull by digest to inspect config, artifacts, and actual behavior.

Digests bind deployments to specific artifacts; labels aid traceability; signatures/provenance/SBOMs and tests supply complementary evidence. Combining these layers with registry permissions, immutable tag policies, retention, and controlled release mechanics reduces the risk of deploying the wrong version, wrong architecture, or unverified images in Docker operations.
