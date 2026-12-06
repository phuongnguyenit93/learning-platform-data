# Promoting the Same Image Across Environments Instead of Rebuilding Ad Hoc

## Goals and Context

In the **Deployment and Recovery** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, we learned how Docker Engine runs containers, builds images with Dockerfile/BuildKit, distributes via registries, configures services with Docker Compose, manages networking/volumes, and secures the supply chain. The key question at release time is: **How do we ensure that the exact version tested in staging is the version deployed to production?**

A common uncontrolled practice is rebuilding the image in each environment:

```text
Developer → docker build → dev image
          → docker build → staging image
          → docker build → production image
```

Even when all three runs use the **exact same Git commit** and tag `v1.4.2`, the resulting builds **are not guaranteed** to have the same bytes, dependencies, base image, build context, CPU architecture, timestamps, build arguments, or build tooling. Consequently, staging tests may not validate the exact artifact deployed to production.

The core pattern of this lesson is **build once, promote the same immutable image**:

```text
Source commit + locked dependencies
            ↓
Build once in a trusted CI process
            ↓
Fixed image / manifest digest in registry
            ↓
Testing + security gates + release approval
            ↓
DEV → STAGING → PRODUCTION
        ↑          ↑
      SAME verified IMAGE DIGEST

Differs per environment:
  configuration, secrets, network, volumes, resources, endpoints, policies
```

**Key distinction:** Image immutability **does not mean** every container instance shares the same runtime state. The same image used across three environments can still read three configuration sets, connect to three databases, mount three volumes, and enforce different security policies. The goal is **never silently changing the program or dependencies by rebuilding** during promotion.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain the differences between **source revision, image tag, image ID/config digest, registry manifest digest, multi-platform image index digest, and a running container**.
2. Show why `image: myapp:latest`, rebuilding with `docker build` in production, and unverified retagging cause **release drift**.
3. Design a pipeline that follows **build once → push to registry → test by digest → promote by exact digest → controlled rollback**.
4. Separate the Docker image from **environment-specific config, secrets, networks, persistent volumes, and data migrations**.
5. Use `docker buildx build`, `docker buildx imagetools inspect`, `docker pull repo@sha256:...`, `docker image inspect`, and `docker compose config` to collect evidence.
6. Understand digest limitations when an image is **copied across registries/repositories**, when manifests are converted, and when a multi-arch index contains multiple platform-specific manifests.
7. Integrate SBOM, vulnerability scanning, provenance/signature verification, image promotion approvals, and least-privilege registry permissions.
8. Deploy with Docker Compose or Docker Swarm using pinned image references; avoid accidentally rebuilding during `up`/deploy.
9. Recognize that rolling back an image **does not automatically roll back** database schemas, volumes, secrets, or user-generated content.
10. Practice using the **same image ID** across two local environments, building a release record, and verifying registry-based promotion in a test environment.

> **Core principle:** A single build produces a **release candidate artifact**. Environments simply **pull/run/configure** that artifact. If you must rebuild because production needs different source code, treat it as a **new artifact**, assign a new release identity, and re-run tests and gates.

## 1. Why Does "Same Source Code" Not Guarantee "Same Image"?

### 1.1. A Build Is a Transformation with Many Inputs

A Docker image can depend on:

| Input | Example | Risk If Unpinned |
|---|---|---|
| Git revision and build context | Commit `abc123`, source folder and `.dockerignore` | Uncommitted working tree, extra files, or wrong context |
| Base image | `FROM node:22-alpine` | Base image tag can be updated |
| Package repositories | `apt-get update`, `apk add`, OS packages | Package versions in the repository change |
| Language dependencies | `npm install`, `pip install`, Maven/Gradle | Semver ranges, missing lockfiles, or external metadata |
| Build tools/BuildKit | Buildx version, builder driver, Dockerfile frontend | Different default behavior, output/platform metadata |
| Build arguments | `ARG APP_ENV`, `ARG VERSION`, `ARG FEATURE` | Enabling/disabling code paths per environment |
| Platform | `linux/amd64`, `linux/arm64` | Different binary contents, base image, and manifest |
| External downloads | `curl https://.../latest.tar.gz` | Unhashed downloads or changing artifacts |
| Build timestamps/metadata | Timestamps, build labels, generated assets | Different digests even when logic is equivalent |
| Secrets and network | Private package credentials, API queries | Leaked secrets or builds depending on stateful servers |

Therefore:

```text
same Git commit
    ≠ same Dockerfile/build context
    ≠ same resolved dependencies
    ≠ same artifact bytes
    ≠ same image digest
```

Locking inputs and aiming for reproducible builds are great practices, but they **do not replace** the rule of promoting a single already-built and verified artifact. Even if two builds produce identical digests, **avoiding rebuilds** still reduces risk and verification overhead.

### 1.2. Anti-Pattern: Building in Staging and Production with the Same Tag

```bash
# Illustrates an anti-pattern; NOT recommended.
docker build -t registry.example.com/shop/api:1.4.2 .
docker push registry.example.com/shop/api:1.4.2
```

If staging and production **each run** these commands independently, the same tag `1.4.2` can point to different images over time; a later push can also **overwrite the tag** depending on registry policy. Production incidents become hard to trace back to "which exact build was tested."

### 1.3. Types of Drift to Manage Independently

| Drift Type | Example | Control |
|---|---|---|
| **Image drift** | Staging uses digest A, production uses digest B | Pin and cross-check digests |
| **Configuration drift** | Same image but `FEATURE_X` env var differs | GitOps/config review; separate intentional vs. accidental |
| **Secret drift** | Production uses an expired token | Secret manager, rotation, audit |
| **Data/schema drift** | Staging DB migrated, production DB not yet | DB migration gating and compatibility tests |
| **Runtime drift** | Different CPU architecture, Docker Engine, security policy | Platform/runtime compatibility matrix |
| **Infrastructure drift** | Different volume sources, network firewalls, permissions | IaC, observability, preflight |

Promoting the same image digest **solves image artifact drift**, not automatic parity across every aspect of every environment.

## 2. Image Identification: Tag, Digest, Manifest, and Platform

A Docker image is typically referenced as `registry/repository:tag` or `registry/repository@sha256:<digest>`. These two forms **are not equivalent**.

### 2.1. Tags Are Mutable Reference Names

```text
registry.example.com/shop/api:1.4.2
registry.example.com/shop/api:stable
registry.example.com/shop/api:latest
```

Tags make releases human-readable, but **they can be reassigned/overwritten** if registry policy allows. `latest` is just an ordinary tag name, **not** a mechanism that automatically finds "the safest or newest version by semver."

Even an apparently immutable tag like `v1.4.2` still depends on registry policy. Enforce authorization, tag immutability where supported, auditing, and digest verification.

### 2.2. Registry Digests Identify Manifest/Index Content

Example placeholder value:

```text
registry.example.com/shop/api@sha256:<64-hex-character-digest>
```

`sha256:` here is the digest of the **referenced OCI/Docker distribution manifest or index**, not simply a Git commit hash. Pulling by digest asks the registry for the object matching that exact hash; changing a tag will not silently redirect a digest-pinned reference to a different manifest.

Do not pass the literal placeholder `<64-hex-character-digest>` when running commands. A real digest typically has 64 hexadecimal characters after `sha256:`.

### 2.3. Distinguishing Image ID from Registry Digest

```bash
docker image inspect IMAGE_REF \
  --format 'ImageID={{.Id}}'

docker image inspect IMAGE_REF \
  --format 'RepoDigests={{json .RepoDigests}}'
```

- `ImageID` is usually the digest of the **image configuration object** stored locally by Docker Engine.
- `RepoDigests` is the list of `repository@digest` references known to the daemon; it can contain multiple refs, so do not blindly grab the first element and assume it is the registry ref to promote.
- `manifest digest` is the reference used across the registry; it may differ from `ImageID`.
- `container ID` and `container image ID` are also distinct identifiers. A recreated container gets a new ID even when using the same image.

**Never substitute** a local daemon image ID for a registry manifest digest when writing a release manifest. Record the exact **registry/repository + registry-verified digest**.

### 2.4. Multi-Platform Images: One Index, Many Manifests

An image providing both `linux/amd64` and `linux/arm64` can have an **OCI image index or Docker manifest list**:

```mermaid
flowchart TD
  R["registry.example.com/shop/api@sha256:INDEX_DIGEST"] --> I["Multi-platform image index"]
  I --> A["linux/amd64 manifest digest"]
  I --> B["linux/arm64 manifest digest"]
  A --> C["amd64 config + layers"]
  B --> D["arm64 config + layers"]
```

Pinning the **index digest** allows each host to select the right platform-specific manifest from the image index when supported. Thus container image IDs/layers on amd64 and arm64 can differ despite sharing the same **top-level index digest**. When comparing artifacts across hosts, also record the **platform** and **selected manifest**.

To inspect:

```bash
docker buildx imagetools inspect registry.example.com/shop/api:1.4.2
docker buildx imagetools inspect registry.example.com/shop/api@sha256:REAL_DIGEST
```

`REAL_DIGEST` must be replaced with a real hash. If an environment runs `linux/arm64` but the image only provides `linux/amd64`, Docker may report no matching manifest or require emulation if configured; **do not rebuild ad hoc directly in production** to fix it. Produce a **new multi-platform release through CI**, test it accordingly, and re-promote.

### 2.5. Same Digest Does Not Mean Identical Runtime Behavior

The same image digest can differ in:

- `APP_ENV`, feature flags, secrets, and external service endpoints.
- CPU architecture selected from a multi-platform index.
- Docker Engine/runtime, kernel, filesystem/volume permissions, and network policies.
- Database contents and schema, external APIs, and clock/locale/timezone.
- Resource limits, memory pressure, capabilities, and security profiles.

These are **runtime/environment differences** that must be tested and managed, not "fixed" by creating three images `app-dev`, `app-staging`, and `app-prod` containing **different code** for the same release.

## 3. Build-Once Architecture — Promote by Immutable Reference

### 3.1. A Release Pipeline with One Trusted Artifact Source

```mermaid
flowchart TD
  C["Reviewed Git commit/PR"] --> B["Trusted CI builder<br/>Dockerfile + lockfiles"]
  B --> P["Push image to registry<br/>record manifest/index digest"]
  P --> V["Scan + SBOM + provenance/signature<br/>verify release candidate"]
  V --> DEV["Deploy DEV by digest"]
  DEV --> T["Integration / smoke / acceptance tests"]
  T --> STG["Deploy STAGING same digest"]
  STG --> A["Approval / change window / policy gates"]
  A --> PROD["Deploy PRODUCTION same digest"]
  PROD --> OBS["Monitor / canary / rollback decision"]
```

In the pipeline:

1. **Build** creates the artifact from identified source code, Dockerfile, dependencies, and toolchain.
2. **Push** uploads the artifact once to a managed registry.
3. **Capture digest** records the digest from build/push output and verifies it via registry inspection.
4. **Release record** links the digest to commit, platforms, build job, tests, SBOM, provenance, and approvers.
5. **Promote** updates only deployment variables/specs to reference the **same digest**, without calling `docker build` again for that release.
6. **Deploy** runs containers with the target environment's config/secrets.
7. **Verify** confirms runtime digest, health, business logic, and security controls, with planned rollback/DR ready.

If a security patch requires changing the image after staging passed, that is a **new release candidate** requiring a new digest and appropriate re-testing. Never "patch the old image in place" with `docker exec`, `docker commit`, or re-tagging/pushing under the same release version without audit.

### 3.2. Environment Promotion Model

Example:

```text
Build job #8421
Git commit:       abc123...
Image ref:        registry.example.com/shop/api@sha256:8e... (illustrative)
Architectures:    linux/amd64, linux/arm64
SBOM:             present/checked
Provenance:       linked to CI run
Approved release: rel-2026-11-30-01

DEV:              same digest image ref above + dev config
STAGING:          same digest image ref above + staging config
PRODUCTION:       same digest image ref above + prod config
```

Do not use `8e...` as a real digest. In the release database, store the full canonical hash, timestamp, and subject repository. "Same image" means **the same verified manifest/index digest** in the target registry, not just the same tag name.

### 3.3. A Release Record Must Be Sufficient to Reproduce the Deployment, Not Just the Build

Minimum fields in a release record:

| Field | Meaning |
|---|---|
| Release ID | Unique identifier for a candidate/approved release |
| Git revision | Reviewed source commit/ref, plus dirty-tree state if any |
| Dockerfile/build context | Specified build inputs |
| Image registry/repository | Where the artifact is stored and permitted to be pulled from |
| **Manifest/index digest** | Artifact identity pinned during deployment |
| Platforms | `linux/amd64`, `linux/arm64`, and platform-specific manifests if needed |
| Builder/CI run | Pipeline ID, builder version, timestamp, signing principal |
| SBOM/provenance/signature | Evidence bound to the exact artifact digest |
| Vulnerability/policy result | Scan result + exceptions with expiry and reviewer |
| Test result | Unit, integration, e2e, security, smoke, and release gates |
| Environment config revision | Version of Compose/stack/IaC/feature-flag settings |
| Database migration version | Schema version compatible with the release |
| Deployment events | Environment, timestamp, approver, actual running digest |
| Rollback target | Previous digest and data rollback conditions |

Never store plaintext secrets or personal data in a release record. Store only **secret references and version identifiers** if needed to prove deployment state, and protect operational logs.

### 3.4. Two Layers of Immutability

**Artifact layer:** Content-addressed digests identify manifests/indexes. Producing different bytes with the same digest that still pass hash checks is infeasible in normal validation; registries check digests per distribution semantics.

**Ownership/retention layer:** A registry can still **delete** manifests/layers or block pull access even though the digest hasn't changed; an old digest does not guarantee an image remains pullable forever. Therefore, maintain retention policies, replicated registries/mirrors, backup/artifact retention, and rollback pull permissions.

An image digest also does not prevent mutations inside a **running container's writable layer**, volumes, or external DBs. Combine immutable images with container hardening, avoid manual code edits inside containers, and verify runtime state.

## 4. Standardizing Build Inputs Before Release

**Build once** is the anchor, yet the build pipeline itself must be trustworthy. Promoting a malicious or mis-built dependency image "unchanged" simply delivers a bad artifact consistently.

### 4.1. Pinning Base Images and Dependencies

Illustrative Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim@sha256:REAL_BASE_DIGEST AS runtime

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=10001:10001 src/ ./src/

USER 10001:10001
CMD ["python", "-m", "src.server"]
```

**Cannot be built verbatim** because `REAL_BASE_DIGEST` is a placeholder and `requirements.txt` and `src.server` are not provided. The purpose is to distinguish **base image pinned by digest** from the **final release image digest**. In real projects, lock dependencies with hashes where the ecosystem supports it, and control the Python package index, Dockerfile frontend, and security updates.

**Important:** Pinning a base digest does not mean ignoring patching. When a base image has a CVE to patch, update the base digest via a PR, build **a new artifact**, scan it, and re-promote. Do not let `FROM latest` drift silently during production builds, nor use pinning as an excuse to keep known vulnerable images.

### 4.2. Using Build Arguments Within Proper Scope

```dockerfile
ARG APP_VERSION
LABEL org.opencontainers.image.version="${APP_VERSION}"
```

Build args can attach metadata/version **shared across all environments** for the same release. However, if you have:

```dockerfile
# ANTI-PATTERN: switching release code by environment at build time
ARG DEPLOY_ENV
RUN if [ "$DEPLOY_ENV" = production ]; then \
      cp prod-code.js app.js; \
    else \
      cp dev-code.js app.js; \
    fi
```

then building `DEPLOY_ENV=staging` and `DEPLOY_ENV=production` creates **two different artifacts**. Staging no longer validates the exact production bytes. A better design is one binary/entrypoint using **runtime config** to select endpoints/log levels/feature flags, unless they are genuinely **two separate products/releases** needing separate test cycles and identities.

### 4.3. Ephemeral Build-Time Secrets Only

Never embed registry tokens/API keys into:

```text
Dockerfile ENV
Docker build ARG when holding secrets
Files COPYed into the image and deleted in a later layer
Uncontrolled build contexts
Layer caches or build stdout logs
```

If the build requires package credentials, use an approved **BuildKit secret mount** or SSH mount. These do not automatically make the whole pipeline safe: still verify how build scripts use the secret and ensure nothing leaks it into the artifact or logs.

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=package_token,required=true \
    sh -c 'test -r /run/secrets/package_token && echo "credential available"'
```

This example only **checks existence** without printing the secret. It does not require passing a real token in a lab exercise.

### 4.4. Build Reproducibility Is a Complementary Control

To make builds reproducible to the same digest when auditing requires it, pay attention to:

- Lockfiles, content hashes, and base image digests.
- Pinned builder/frontend versions and clean build context.
- Deterministic file ordering/timestamps/archiver flags where supported by the ecosystem.
- Locale/timezone/UID/GID/file modes inside the image.
- Trusted network dependency mirrors and pinned downloaded artifacts.
- Platform/architecture-specific compilation flags.
- Build provenance to trace **who built from which source**.

However, **you do not need bitwise-reproducible builds** before applying "build once, promote"; they are **two independent, complementary goals**. A single build with a fixed digest suffices to ensure environments reference the same artifact, while reproducibility adds independent verifiability.

## 5. Building and Pushing a Release Candidate Under Control

This section outlines a **typical workflow for an authorized CI runner**, not commands to run verbatim on a production Docker host. The registry/repository, credentials, image platforms, network, and builder must be prepared by the release owner.

### 5.1. Separating Build Permissions from Deploy Permissions

| Component | Minimum Required Permissions | Should Not Have |
|---|---|---|
| Trusted CI builder | Read reviewed source, fetch dependencies, push to candidate repository | Production DB access, root SSH to all hosts |
| Scan/verifier | Read image digest, metadata/attestations, generate findings | Permission to modify image after scanning |
| Staging deployer | Pull digest, update staging service/config | Permission to overwrite production image/tag |
| Release approver | Verify gates and sign/approve release record | Direct container filesystem edits to "patch" |
| Production deployer | Pull approved digest, update deployment spec | Permission to build/push arbitrary source in production |
| Rollback operator | Select previous-approved digest and compatible config | Ability to arbitrarily delete registries/volumes/backups |

A strong "build once" pipeline has **separated permissions and audit trails**: production only **consumes approved artifacts**, without exposing compilers or package registries on servers unnecessarily.

### 5.2. Illustrative Multi-Platform Build with Buildx

```bash
# Command template for a registry-authorized CI runner; DO NOT run verbatim.
REGISTRY=registry.example.com
REPOSITORY=shop/api
RELEASE_ID=release-2026-11-30-01
IMAGE="$REGISTRY/$REPOSITORY"

# Select/inspect the CI-managed builder before building.
docker buildx ls
docker buildx inspect

# Build once and push artifact; flags depend on Buildx/BuildKit backend.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --provenance=true \
  --sbom=true \
  --tag "$IMAGE:candidate-$RELEASE_ID" \
  --metadata-file build-metadata.json \
  --push \
  .
```

**Notes:**

- The Dockerfile/project context `.` must be a clean, reviewed/checked-out source revision.
- The builder must support the chosen platforms; cross-platform builds may require native workers or appropriate emulation. Tests must cover real architectures.
- `--provenance`/`--sbom` availability and attestation output depend on Buildx/BuildKit version and exporter/registry; **verify they actually exist** rather than relying solely on flags.
- `build-metadata.json` is a build output; protect it as a CI artifact and inspect its contents before sharing.
- If a build fails, **never skip scans/gates or rebuild in production** to "meet a deadline." Fix the pipeline and produce a new candidate.

### 5.3. Capturing the Exact Digest After Push

```bash
# Illustrative syntax; requires the candidate tag to exist.
docker buildx imagetools inspect \
  registry.example.com/shop/api:candidate-release-2026-11-30-01
```

Output typically includes `Digest: sha256:...`, media type, and platform manifests. When an image is multi-platform, the record should log the **top-level index digest** and platforms. Buildx metadata files may contain `containerimage.digest` (depending on version/exporter), but must be **reconciled with the registry**.

Do not use this shortcut:

```bash
# DO NOT treat this value as always equal to the manifest digest just pushed.
docker image inspect IMAGE_TAG --format '{{.Id}}'
```

`ImageID` from a local daemon may be the config digest of a single-platform image or another store-dependent artifact. If CI uses the classic image store and Buildx pushes multi-platform directly from the builder, local `docker images` may not even show the full pushed index.

### 5.4. Verifying Pull by Digest

Once the registry publishes a real digest:

```bash
# Assumes RELEASE_REF has been replaced with a valid reference.
RELEASE_REF='registry.example.com/shop/api@sha256:REPLACE_WITH_REAL_DIGEST'

docker pull "$RELEASE_REF"
docker image inspect "$RELEASE_REF" \
  --format 'Id={{.Id}} Architecture={{.Architecture}} OS={{.Os}}'
```

This example uses a placeholder and will not run until replaced with a real digest. With a multi-platform index, Docker selects the artifact matching the host's platform unless specified otherwise; local `.Id` can differ between amd64 and arm64. **Do not interpret different `.Id` values across platforms as a rebuilt release image.**

### 5.5. Do Not Mutate Candidate Tags After Testing

A release candidate tag is convenient for humans, but **should not be the sole identifier** in deployment specs. If another CI run pushes the same tag again, earlier tests validated artifact A while staging or production might pull B.

Apply one or more controls:

- Unique candidate tags by release ID + commit + CI run.
- Registry tag immutability/retention, auditing, and permissions.
- Capture/verify the manifest digest immediately after push.
- Deployment manifests using `repo@sha256:<digest>` or `repo:human-tag@sha256:<digest>`.
- Admission/pre-deploy policy permitting only the approved subject digest.
- Registry retention long enough for rollbacks.

In `tag@digest`, the **digest** identifies the selected content; the tag is human context that can mislead if changed. Use a unified release record structure to avoid operating against stale tags.

## 6. Testing **the Exact Artifact** That Will Be Promoted

A system can build once yet accidentally test a different image:

```text
CI build candidate:  sha256:AAA
Integration tests:   pull :latest → sha256:BBB
Production:          sha256:AAA
```

Even green tests **do not prove** artifact AAA was tested. Bind test inputs to the release digest.

### 6.1. Types of Tests to Bind by Digest

| Gate | Checks | Evidence Stored with Release |
|---|---|---|
| Image validation | Does manifest/index have exact digest/platform and pass base policy? | Digest + platform list |
| Unit tests | Source logic before/during build | Test result + source revision |
| Container smoke test | Process start, entrypoint, file permissions, signal handling | Image ref digest + redacted container logs |
| Integration tests | DB/cache/queue/API contracts with test dependencies | Digest + dependency image refs + test run |
| Security scan | OS/runtime dependency vulnerabilities, malware/policy per tool | Scan report linked to digest + DB timestamp |
| Supply-chain verification | Signature/provenance/SBOM/trusted builder | Verified subject digest/identity |
| Platform matrix | amd64/arm64 running on compatible OS/runtime | Image index digest + platform-specific test results |
| Staging acceptance | Business flows, performance, and observability | Staging deployment record with digest |
| Production canary | Traffic slice, error/latency/SLO gates | Running digest + rollout metrics |

Not every team needs every single tool, but chosen gates must **target the same subject artifact** and match the service's risk profile.

### 6.2. Avoid Pulling Mutable Tags in Tests

Anti-pattern:

```yaml
services:
  api:
    image: registry.example.com/shop/api:latest
```

Testing pattern:

```yaml
services:
  api:
    image: ${RELEASE_IMAGE:?RELEASE_IMAGE_is_required}
```

Provided by pipeline:

```text
RELEASE_IMAGE=registry.example.com/shop/api@sha256:<actual-approved-digest>
```

Here `RELEASE_IMAGE` is a **reference string**, not an environment variable modifying binary code. Compose interpolation substitutes the image reference before creating the container. A placeholder digest value is not a real artifact; supply it from the CI release record.

### 6.3. Re-Run Tests If the Candidate Artifact Changes

If the image digest changes because of:

- Base image/OS package updates.
- Source/dependency rebuilds.
- Adding/editing labels/config metadata.
- Architecture or multi-platform index changes.
- Repacking/recompressing/converting manifests in a way that alters the digest.

then it is a **different artifact identity**. Do not carry over "approval of the old digest" to the new digest just because the tag or source commit matches. Some business tests may be reused under policy, but you must at least **verify provenance, image content differences, and appropriate release gates for the new artifact**.

### 6.4. Promotion Approval Does Not Guarantee the Environment Has the Right Data

Staging tests pass on digest A, yet production has a different volume/database state—such as an older schema, different file permissions, or different resource limits. Production deployment still requires **migration compatibility preflight, secrets/IAM, network/storage readiness, healthchecks, and backups**. Keeping the image identical is very helpful, **not sufficient** to guarantee identical application behavior.

## 7. Three Ways to Promote Artifacts and Their Limitations

### 7.1. Simplest Method — Single Repository + Digest

```text
Shared registry, role-based ACLs:
registry.example.com/shop/api@sha256:AAA

dev      pulls ...@sha256:AAA
staging  pulls ...@sha256:AAA
prod     pulls ...@sha256:AAA
```

Advantage: No copy/re-tagging needed and digest comparison is crystal clear; only deployment configs change to reference the approved release candidate. The registry needs sufficient retention/availability and pull-access controls across networks/environments.

This is usually the **easiest approach to prove** you promoted the exact same artifact, because all three environments pull the **same registry/repository subject**.

### 7.2. Same Registry, Adding Human-Readable Promotion Tags

You can apply a tag such as `approved-2026-11-30` or `prod-1.4.2` pointing to the tested manifest **if the registry supports it**. However, final deployments should still use the **digest** and verify that the new tag points to the approved artifact.

```text
candidate-release-8421  → sha256:AAA
approved-release-8421   → sha256:AAA
production manifest     → repo@sha256:AAA
```

Adding a tag is not a rebuild. Still, tags can be mutable, requiring auditing, IAM, and safeguards against out-of-band overwrites of "stable" tags.

### 7.3. Copying to Another Registry Across Isolated Environments

Some organizations isolate the production registry in a separate account, region, or network. In that case, the pipeline must perform an **image transfer/copy**, not rebuild source. One crucial detail applies:

> **Do not assume the manifest digest in the destination registry always matches the source manifest digest if the copy tool converts media types, rebuilds indexes, recompresses layers, or drops platforms/attestations.**

A byte-preserving transfer preserves the digest, whereas a copy/retag/push through a local single-platform Docker Engine can alter manifest/index structure or strip multi-platform/attestation references. Therefore, you must:

1. Record the **source reference + source index/manifest digest**.
2. Choose a copy tool capable of preserving multi-platform manifests and OCI referrers/attestations when needed.
3. Never pull a single platform, run `docker tag`/`docker push`, and call it "copying a multi-arch image" without verification.
4. Inspect the **destination manifest/index digest + platform list + image content** and signatures/attestations at the destination registry.
5. Record the **source digest → destination digest** mapping when digests change due to repacking, along with evidence that content/chains were verified.
6. Point production deployments to the **verified destination repo@digest**, never to a digest absent from the destination repository.

If company policy requires a **byte-for-byte identical manifest digest**, accept only byte-preserving copy processes verified by registry digest inspection. If the digest changes, do not loosely call it "still the same artifact"; treat it as a **new artifact subject or an equivalence-verified copy** per release policy.

### 7.4. Offline/Air-Gapped Promotion

For environments disconnected from a shared registry, image artifacts can be transferred over a controlled channel. `docker image save`/`docker image load` can help export/import images, but:

- A tar file of **one platform** does not prove you transferred an entire multi-platform image index.
- `docker image load` can import a local image without its original `RepoDigests`, so never declare registry identity from local image ID alone.
- Signatures, SBOM, provenance, and registry referrers may need **separate** export/import or a supported OCI artifact workflow.
- Verify archive checksums, source digest/platforms, trust metadata, and the **loaded output image** before running.

In air-gapped setups, if an internal production registry is deployed, prefer importing the artifact into it and **verifying the digest from the destination registry**; never rebuild source on a production host just because the public registry is unreachable.

## 8. Environment-Specific Configuration: One Image, Multiple Runtime Configurations

An immutable image does not mean the app uses the same DB address, secrets, or resources everywhere. Rather than baking environment-specific code/config into the image, use **versioned, controlled runtime configuration**.

### 8.1. Separating What Should Be Immutable from What Must Differ

| Component | Appropriate Management | Reason |
|---|---|---|
| Application binary/libraries | **In the image**, digest-pinned | Exact artifact tested and promoted |
| Runtime/OS dependencies | **In the image**, locked | No ad-hoc `apt install`/`npm install` on prod start |
| Entrypoint and non-sensitive defaults | Image or config defaults | Controllably overridable if needed |
| Public hostname/port | Compose/stack/IaC/ingress config | Topology differs per environment |
| Database endpoint | Runtime config/secret references | Avoid rebuilding just to switch DB |
| Database passwords/API keys | Secret manager/Swarm secret/credential provider | Keep secrets out of images/labels/logs |
| Feature flags | Audited runtime config/feature-flag service | Can change behavior; needs compatibility tests |
| CPU/memory reservations | Deployment manifest | Scale varies by environment |
| Named volumes/bind sources | Runtime/service config + storage provisioning | Never bake business data into images |
| Migrations/data schema | Versioned migration artifact/workflow | Rollback/compatibility must be planned |
| TLS certs and identities | CA/cert manager/secret issuer | Separate lifecycle and permissions per environment |

A release record should bind the **image digest** to the **environment configuration revision**, while keeping the two change types **clearly distinct**. Changing production config without changing the image digest is still a **deployment configuration change** requiring review, testing, and rollback planning.

### 8.2. Runtime Config via Environment Variables

In Compose:

```yaml
services:
  api:
    image: ${RELEASE_IMAGE:?Set_RELEASE_IMAGE_to_an_approved_digest}
    environment:
      APP_ENV: ${APP_ENV:?APP_ENV_required}
      DB_HOST: ${DB_HOST:?DB_HOST_required}
      DB_PORT: ${DB_PORT:-5432}
      LOG_LEVEL: ${LOG_LEVEL:-info}
```

The pipeline provides `RELEASE_IMAGE` with the exact same **digest** across environments while the remaining variables differ. `APP_ENV=production` does not **rebuild the image**; it merely configures the running container process.

**Caveat:** An environment variable can alter behavior or even activate less-tested code paths. Configs still need review, integration tests, and observability. Never use `APP_ENV` to silently load external source files outside the image in production.

### 8.3. Secrets Should Not Live in Exposed `.env` Files

Compose `.env`/`--env-file` supports **variable interpolation**, while service `env_file` supports **injecting runtime environment variables** per Compose semantics. Neither is a **secret manager** by default. Values can appear in process environments, config output, `inspect`, or logs.

Example of distributing a secret in Compose (design illustration only):

```yaml
services:
  api:
    image: ${RELEASE_IMAGE:?}
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

This applies only if **the app supports reading secrets from a file path**. Local Compose implements file-sourced secrets with security/permission limits different from Swarm secrets; the source `./secrets/db_password.txt` must still be protected outside Git and public backups. Do not assume `secrets:` automatically encrypts the host file at rest.

With Swarm, `docker secret`/service secrets use a different distribution mechanism; manage deployer/manager access, rotation/versioning, and per-service secret access. Secret updates do not require rebuilding the image, though they may require a **service update/recreate** depending on app and platform to pick up the new value.

### 8.4. Config Files and Read-Only Mounts

An app may read YAML/JSON config from `/etc/myapp/config.yaml`. Supply the file via an environment-appropriate mount/config mechanism while keeping the **image digest unchanged**:

```yaml
services:
  api:
    image: ${RELEASE_IMAGE:?}
    volumes:
      - type: bind
        source: ./config/runtime.yaml
        target: /etc/myapp/runtime.yaml
        read_only: true
```

**Note:** `./config/runtime.yaml` must exist on the **Docker daemon host** per context/Compose file semantics; with a remote daemon, a local client file is not automatically transferred as a bind source. Docker Desktop adds a file-sharing layer; Swarm service scheduling requires the source to exist on the task's node or use Swarm configs/a managed backend.

Never edit files inside a container via `docker exec` in production to change config; new containers will not inherit changes from the writable layer. Update the **runtime config source of truth** and redeploy/reload per the app's contract.

### 8.5. Volumes and Schemas: Same Image Does Not Mean Same Database

```text
Staging:
  image repo@sha256:AAA
  DB = staging-db, volume staging-data

Production:
  image repo@sha256:AAA
  DB = prod-db, volume prod-data
```

Both environments run the **same code**, but with **separate data and permissions**. That is the intended design. Production's DB may be on a different schema version than staging; the pipeline must verify compatibility/migration and backups instead of "rebuilding a production image to bake in a different schema."

Never include real database contents inside image layers. Never run `docker compose down -v` in production rollouts/rollbacks without an explicit data verification and backup procedure.

### 8.6. Environment Parity Does Not Mean Copying Production Secrets/Data to Staging

Staging should resemble production in **topology, security policy, resource envelope, and dependency versions** where feasible, but copying personal data, production secrets, or production IAM permissions into staging is not permitted by default.

Use synthetic or properly sanitized data under staging policies and credentials. The goal of parity is **testing interfaces, behavior, and runtime constraints**, not erasing security isolation between environments.

## 9. Deploying the Same Image with Docker Compose

Docker Compose is convenient for single-host deployments or test environments. Distinguish a **Compose project** from a **Swarm service**: `docker compose up` does not schedule containers across Swarm worker nodes.

### 9.1. Shared Compose File, Digest-Pinned Reference

**Design example** for a prebuilt API:

```yaml
name: shop-api

services:
  api:
    image: ${RELEASE_IMAGE:?Approved_image_digest_required}
    user: "10001:10001"
    read_only: true
    ports:
      - "${HOST_BIND_ADDRESS:-127.0.0.1}:${HOST_PORT:-18080}:8080"
    environment:
      APP_ENV: ${APP_ENV:?APP_ENV_required}
      DB_HOST: ${DB_HOST:?DB_HOST_required}
      LOG_LEVEL: ${LOG_LEVEL:-info}
    volumes:
      - appdata:/var/lib/myapp
    tmpfs:
      - /tmp

volumes:
  appdata: {}
```

This YAML is a **configuration skeleton**: the application image must genuinely support non-root execution, a read-only rootfs, the writable path `/var/lib/myapp`, and listening on port 8080. Otherwise, adjust the image/application contract through CI and publish a new digest—never `chmod` or install packages inside a container.

Production does not have to use the same host port or replica count as staging. However, **`image:` must reference the exact approved digest**.

### 9.2. Passing the Release Ref Without Baking It into the Image

Assume the CI/deployment tool provides real values:

```text
RELEASE_IMAGE=registry.example.com/shop/api@sha256:<approved-digest>
APP_ENV=staging
DB_HOST=staging-db.internal
HOST_PORT=18080
```

Production uses the same `RELEASE_IMAGE` with different `APP_ENV`, `DB_HOST`, host port, secrets, and volumes. Do not include production passwords in these examples.

When using `--env-file` for Compose interpolation, protect the file and distinguish it from the **container runtime environment**; variables in `.env` do not enter the container unless the service explicitly declares them or uses `env_file`.

### 9.3. Verifying the Effective Model Before Deploy

```bash
# Template: replace project, file paths, and env-file with real authorized resources.
docker compose --project-name shop-staging \
  --env-file staging.env \
  -f compose.yaml config --images
```

`config --images` inspects the interpolated Compose model's image references while reducing the risk of printing environment variables/secrets directly. `docker compose config` **does not redact fields** and can expose sensitive data, so view/store full output only in secure locations.

**Mandatory check:** Output must show `registry.example.com/shop/api@sha256:<approved-digest>` matching the release record, with no `:latest` or unpinned candidate tag.

### 9.4. Pulling and Starting Without Building

On an authorized daemon/container host:

```bash
# Illustrative commands using existing files and a real digest.
docker compose --project-name shop-staging \
  --env-file staging.env -f compose.yaml pull

docker compose --project-name shop-staging \
  --env-file staging.env -f compose.yaml up -d --no-build
```

`--no-build` is a guardrail against accidentally building services (if another Compose file defines `build:`); an even cleaner design is **deployment Compose files containing no `build:` blocks**. `pull` by digest requires registry access and a matching platform. `up` can recreate containers to apply config/image changes; it does not automatically "migrate" volumes/DBs.

Production hosts should not run `docker compose build` or `docker build` in a release workflow meant to promote signed/approved artifacts. Builds belong in trusted CI.

### 9.5. Verifying the Running Container

```bash
docker compose --project-name shop-staging \
  --env-file staging.env -f compose.yaml ps

docker compose --project-name shop-staging \
  --env-file staging.env -f compose.yaml logs --tail 80

# From the right Docker daemon host, replacing CID with the actual container ID:
docker container inspect CID \
  --format 'RequestedImage={{.Config.Image}} LocalImageID={{.Image}}'
```

`RequestedImage` reflects the reference declared when the container was created; `LocalImageID` is the content/config identity for the platform the daemon runs. For multi-platform images, do not compare amd64/arm64 machines by demanding identical `.Image` IDs; verify against the **release index digest + selected platform** and registry evidence.

`docker compose ps` and logs cover only part of runtime verification. Add readiness/healthchecks and **business smoke tests** against that environment's DB/config.

### 9.6. A Note on Volumes and Project Names

Compose typically prefixes volume names with the project name (unless configured with an explicit name or `external`). Changing from `shop-staging` to `shop-prod` creates/references **a different volume**, even with the same image digest and container mount path.

That environment separation is desirable, but during **rollback or recreate within the same environment**, ensure the right volume identity is preserved; never run `down -v` to "ensure a clean image" if the volume holds valuable data.

### 9.7. A Deploy Command Is Not Proof of Approval

Anyone with full Docker Engine privileges can run a different image outside the pipeline. Use **trusted deployers, IAM, deployment logs, image digest verification, and policy checks**. In rootful Docker, Docker API access grants broad host administrative power; never give the Docker socket to an application to self-promote images.

## 10. Deploying the Same Image with Docker Swarm

Docker Swarm schedules **service tasks** across multiple nodes, unlike `docker compose up` on a single Engine. When promoting an image, the **service specification** must reference the same approved image digest; Swarm managers and workers need registry access and matching platform-specific artifacts.

### 10.1. Updating a Service by Digest

Suppose a Swarm service `shop_api` exists and the release process is approved. An authorized Swarm manager operator can run:

```bash
# COMMAND TEMPLATE; set a real reference after approval, do not run on production as a lab.
RELEASE_REF='registry.example.com/shop/api@sha256:REPLACE_WITH_REAL_DIGEST'

docker service inspect shop_api \
  --format 'Before={{.Spec.TaskTemplate.ContainerSpec.Image}}'

docker service update \
  --image "$RELEASE_REF" \
  --update-parallelism 1 \
  --update-delay 15s \
  --update-monitor 30s \
  --update-failure-action rollback \
  shop_api
```

Update control flags depend on Docker Engine/Swarm version and service characteristics. **Do not treat this as a guaranteed zero-downtime recipe**: a single-replica service, host-mode published ports, inability to run mixed versions concurrently, or incompatible database migrations can still cause disruption.

`--update-failure-action rollback` reacts to failures Swarm observes during the update monitor window. It **does not know** if a business query returns wrong data or if a database schema changed; combine it with application-level verification and rollback policies.

### 10.2. Observing Rollout and Actual References

```bash
docker service ps --no-trunc shop_api
docker service inspect shop_api --pretty
docker service inspect shop_api \
  --format 'DesiredImage={{.Spec.TaskTemplate.ContainerSpec.Image}}'
```

During a rolling update, some tasks may still run the **old digest** while others run the **new digest**. `Spec.TaskTemplate.ContainerSpec.Image` shows the service's desired image, **not proof** that every running task has converged. Use task history/node mappings and `docker container inspect` on the **actual workers** when verifying individual containers.

The Swarm manager can resolve an image tag to a digest at deploy time depending on registry access and resolution rules at update time. To eliminate ambiguity, supply the **explicit `repository@digest` from the release record** upfront.

### 10.3. Worker Platforms and Registry Auth

When a swarm mixes amd64 and arm64 nodes, the index digest must contain matching platform manifests. If a platform is missing, tasks can enter `Rejected`/pull errors. Never rebuild source on individual workers to patch around it; the release pipeline must publish a tested artifact covering those platforms.

If the registry is private, grant **managed pull access** to workers. Docker Swarm supports passing registry auth during deploy/update via appropriate flags, but you must understand credential lifecycles, scope, and risks; **never share an unrestricted admin registry token** just so tasks can pull images.

### 10.4. Docker Stack and Compose Spec Limitations

Simple Stack file example:

```yaml
version: "3.8"

services:
  api:
    image: registry.example.com/shop/api@sha256:REPLACE_WITH_REAL_DIGEST
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        delay: 15s
        failure_action: rollback
        monitor: 30s
      rollback_config:
        parallelism: 1
    networks:
      - public

networks:
  public:
    driver: overlay
```

This is a **non-deployable template until the digest is replaced and a suitable Swarm exists**. `docker stack deploy` supports a subset/legacy Compose v3 syntax, **not the entire modern Compose Specification**. Inspect warnings, `service inspect`, and labels/runtime results; do not assume a file running in local Compose behaves identically on Swarm.

```bash
# ONLY an example Swarm admin operation with proper authorization/change plan.
docker stack deploy -c stack.yml shop
docker service ps --no-trunc shop_api
```

`docker stack deploy` updates live services and triggers rolling updates; never run it in production just to test syntax. In real environments, render the image digest from the **approved release record** and archive the effective service spec for audit.

### 10.5. Swarm Rollback Is Not Database Rollback

```bash
# Use only within an approved change/incident runbook:
docker service rollback shop_api
```

This command reverts the service specification/update to its previous state under Swarm rollback semantics. It **does not undo** files in named volumes, DB migrations, data written by the new version, rotated secrets, or external API side effects. Separate **application rollback** from **data recovery/forward fix**.

### 10.6. Task Rescheduling and Persistent Storage

A new Swarm task on another node **does not automatically carry over local volumes** from the old task. Promoting the same image digest does not solve data durability when services move between hosts. Stateful apps require shared/replicated backends or explicit placement/recovery plans. A successful image rollout does not prove the right dataset is mounted or application data is intact.

## 11. Supply-Chain Policy: Verifying Artifacts Before Deploy

A digest provides **content identification**, yet a digest alone **does not show whether an image is trustworthy, built from valid source, or free of vulnerabilities**. Release promotion needs separate controls for provenance, signatures, SBOMs, push permissions, and policy.

### 11.1. Questions to Verify Before Approval

| Question | Evidence Type |
|---|---|
| Who built the artifact? | CI builder identity and provenance |
| From which source commit? | Review/merge record and source revision |
| What Dockerfile/base/dependencies? | Build metadata, lockfiles, base image refs |
| What is the candidate's digest? | Registry manifest/index digest |
| What is inside the artifact? | SBOM packages/versions (not just image tag) |
| Vulnerability/policy result? | Digest- and time-bound scan, documented exceptions |
| Is the signature trusted? | Verified signing identity/key, trust root, and artifact subject digest |
| Do architectures match? | Multi-platform index and platform test results |
| Was the exact image tested? | Digest-bound CI/test deployment records |
| Did anyone alter/tag/copy post-approval? | Registry audit/immutability and destination verification |
| Are prod config/DB compatible? | Environment revision, schema compatibility, preflight |
| Is rollback/restore possible? | Previous digest retention, backups, tested runbook |

**Never treat a self-generated SBOM file or a "signed" log line as proof** without **cryptographic verification bound to the exact artifact digest**. Scanners have false positives/negatives; policy must define severity, fixability, exceptions, and expiration.

### 11.2. Provenance, Signatures, and SBOM Are Separate Layers

```mermaid
flowchart LR
  D["Approved image digest"] --> P["Provenance<br/>who/build source/build environment"]
  D --> S["Signature<br/>who attests to this artifact"]
  D --> B["SBOM<br/>packages/dependencies"]
  D --> V["Vulnerability scan<br/>policy at check time"]
  D --> T["Test evidence<br/>exact artifact/platform"]
```

- **Provenance:** Describes the build process/source/materials per the schema and detail supported by the builder.
- **Signature:** Cryptographic proof of the signer and artifact subject; trust identity/policy must be verified.
- **SBOM:** Inventory of components/packages detected by analysis tools; does not automatically catch all vulnerabilities.
- **Vulnerability scan:** Checked against updated vulnerability feeds; results can change over time **even though the digest stays unchanged**.
- **Test result:** Proves tested behavior within scope/environment; does not replace verifying image origin.

Do not assume ordinary `docker pull` **automatically enforces organizational signature policies**. Enforcing signature policy requires a configured, audited verifier, admission gate, or deployer check.

### 11.3. Post-Copy Checks Across Registries

When source and production registries differ, verify:

1. Source digest, destination digest, and transfer mapping are logged.
2. Multi-platform index did not lose platforms; all manifests copied completely.
3. SBOM, provenance, and signatures/OCI referrers remain retrievable and verifiable at the target registry.
4. Destination permissions/retention are appropriate and protected from unauthorized overwrites.
5. Deployment refs use the real **destination `repo@digest`**.
6. An audit record shows who copied from which source and when.

If the digest changed due to format conversion, **never apply the source digest's signature as if it automatically signed the new destination digest**. Perform policy verification/attestation or re-sign the new subject via a trusted promotion authority under an approved workflow.

### 11.4. Do Not Confuse "Vulnerability-Free" with "Approved Release"

No scanner guarantees 100% safety. A release approval typically rests on:

- Security gates and reasoned/time-bound exceptions.
- Verified CI provenance and signatures.
- Regression tests, healthchecks, and SLO readiness.
- Environment-specific security controls (non-root, read-only rootfs, secrets, networking).
- Rollback/recovery readiness.

An immutable image digest can still have a critical CVE discovered **after release**. When that happens, issue a new patch release with a new digest; never delete or overwrite old release metadata to "clean up history."

## 12. Registry Governance, Permissions, and Retention

The registry is the **artifact distribution path**. If production cannot pull an approved digest because registry garbage collection deleted it or credentials expired, build-once remains valid in theory while the service **cannot recover**.

### 12.1. Separating Repositories and Permissions

Control model:

```text
trusted CI builder:
  PUSH candidate repo

release verifier/promoter:
  READ candidate + VERIFY + CREATE approved ref/copy

staging deployer:
  PULL approved digest

production deployer/runtime:
  PULL approved digest, no PUSH

registry administrators:
  Manage retention/cleanup/audit under separate controlled privileges
```

Never grant production runtime `push/delete` permissions on the registry just because it pulls images. Never share one personal account password across CI and production; prefer machine identities, short-lived credentials, and scoped permissions.

### 12.2. Tag Immutability, Digest Retention, and Garbage Collection

- **Tag immutability:** reduces accidental or malicious overwrites of published tags; does not replace digest pinning.
- **Digest reference:** prevents tag drift, but does not protect pullability if the manifest is deleted.
- **Retention:** keeps both current and previous-approved release digests long enough for rollback/DR.
- **Garbage collection:** may purge unreferenced blobs/manifests per registry policy; verify before running cleanup.
- **Replication/mirroring:** preserves pull capability during primary registry outages, but verify digests/platforms and how trust/signatures carry over.

A rollback runbook stating only "redeploy `api:1.3.9`" is inadequate if the tag moved or was deleted; keep **previous-approved `repo@digest` + compatible data backup**.

### 12.3. Controlling Docker Daemon Access on the Deployer Side

Users/tools with rootful Linux Docker Engine access can generally manipulate host-level resources. Running CI jobs on untrusted pull requests with raw access to the production Docker socket is extremely high risk.

Separate the trusted builder, image promotion job, staging/production deployers, and runtime. Use remote API/SSH/TLS with controlled identities and allowlists/policy gateways where needed; never mount `/var/run/docker.sock` into a public-facing API so it can update itself.

## 13. Rollout Strategies Do Not Replace the "Same Artifact" Rule

Digest pinning establishes **which version** is deployed; rollout strategies decide **how many users** are exposed before an issue is caught. Rolling, blue-green, and canary deployments can all use the same approved release digest in platform-appropriate ways.

### 13.1. Rolling Update

```text
Initial: [A] [A] [A]
           ↓
Wave 1:  [B] [A] [A]
           ↓
Wave 2:  [B] [B] [A]
           ↓
Final:   [B] [B] [B]

A = previous-approved digest
B = newly-approved digest
```

Advantage: gradually replaces instances; supports wave rollback if compatible. Limitation: for a window, **both image versions serve simultaneously** and must remain compatible with databases, message schemas, and APIs.

In single-host Compose, `docker compose up` recreates service containers per config; do not implicitly treat it as having a full orchestrator's rolling/canary policies. Swarm supports update options, yet readiness and traffic checks are still needed.

### 13.2. Blue-Green

```text
Blue environment:  release digest A ── active traffic
Green environment: release digest B ── smoke tests
          ↓ approval
Traffic switch to Green
          ↓ observe
Keep Blue available during rollback window
```

Green runs the **exact tested image digest B**, not a separate build of B. Ensure:

- Green has properly scoped configs/secrets and backend access without corrupting data.
- Database schema/API remain valid for both A and B during the rollback window.
- Traffic switching, retries, and session handling are designed.
- Blue and Green do not run **competing migrations** or dual writers on a stateful local volume.
- Digest/traffic shifts are audited, not just renaming `green:latest`.

### 13.3. Canary

A slice of production traffic routes to instances running digest B while the remainder stays on digest A. Gating relies on error rates, latency, business KPIs, security signals, and compatibility. With Compose, an external proxy/router or deployment layer is needed to split traffic percentages; **plain Compose `up` has no canary policy**.

When a canary fails, route traffic back to A or roll back B tasks per runbook. With DB migrations, if B already wrote data A cannot interpret, **shifting traffic back to A can cause data errors**. Design rollback compatibility before starting a canary.

### 13.4. Healthcheck Differs from Business Readiness

A `healthy` container can still return wrong results due to an incompatible DB schema, wrong feature flag, or rejected backend permissions. Include:

- Startup health: process/runtime dependencies ready.
- Readiness: service can accept traffic under current config and backends.
- Business smoke: a minimal authorized transaction/flow executed end-to-end.
- Post-deploy monitoring: error budget, error rate, p95/p99, saturation, queue lag.
- Negative tests: no exposed debug endpoints, secrets, or admin privileges post-promotion.

Docker `HEALTHCHECK` has specific semantics and deployment-dependent support; **it does not enforce business gates** or traffic splitting on every platform. Never treat healthcheck exit 0 as proof that data is intact.

### 13.5. Promotion Gates Must Block Rebuilds

A sound pipeline should fail when a production deployment manifest:

- Contains `build:` or image-build scripts in the production stage.
- Uses only `:latest` or mutable tags without digest verification.
- Uses a digest differing from the release record.
- Lacks required artifact/certificate/signature/provenance evidence per policy.
- Lacks required production platforms.
- Lacks a valid rollback target/retention plan.

Never "make it green" by building an image from Git directly in production. First determine **which artifact was approved** and why the registry could not serve it.

## 14. Database Migrations and Cross-Release Compatibility

Even a consistently promoted image can break production if the current schema is incompatible. Database migrations must not be hidden behind an image tag or run uncontrolled on every replica.

### 14.1. Application Rollback After Migration

```text
Before deploy:
  image digest A
  DB schema version 10

After deploy:
  image digest B
  DB schema version 11
  Production records written by B under schema 11

Image rollback:
  image digest A
  DB still at schema 11 (with data written by B)
```

Reverting to image A **does not revert the schema or transactions**. If A only understands schema 10, rollback can **fail or corrupt data**. Separate **image rollback** from **database restore/migration rollback**.

### 14.2. Expand–Migrate–Contract for Coexisting Versions

A commonly effective sequence:

1. **Expand:** add new tables/columns/indexes in a **backward-compatible** way; retain legacy fields.
2. **Deploy B:** the new image reads/writes compatibly; during rolling updates, image A remains active.
3. **Backfill:** migrate legacy data via an idempotent, monitored job.
4. **Verify:** check data invariants, error rates, performance, and rollback path.
5. **Contract:** drop legacy structures in a **later release**, once no code/consumers depend on them.

Not all migrations can follow this pattern. Destructive changes or data format rewrites require downtime, data backups/PITR, and dedicated upgrade procedures. Never assume `DROP COLUMN` can be safely rolled back just because the old image digest remains in the registry.

### 14.3. Do Not Let Every Replica Run Risky Migrations

In multi-replica Swarm or Compose setups, if each container entrypoint runs schema migrations without locking, races or repeated runs can occur. Use a **migration job/controller** operated under policy:

- Versioned migration files in the release artifact or a dedicated migration artifact.
- Single-writer/migration-lock/transaction semantics supported by the DB.
- Executed after backup and before/between rollouts per compatibility plan.
- Clear logs, metrics, and failure handling without dumping sensitive data.
- Do not assume automatic migration rollback; for many schema changes, a **forward fix** is safer.

### 14.4. Configuration Changes Can Also Break Rollback

A new release may require `NEW_FEATURE_API_KEY` or change `DB_HOST`, session formats, message contracts, or queue formats. Rolling back to A after deleting old secrets/configs or changing message schemas can cause A to fail even if the DB schema did not change.

Document a **compatibility matrix** linking application digest, config version, secret references, and data schema. Keep required versions during the rollback window per security policy; never keep expired/revoked keys active solely to preserve an unpermitted rollback.

### 14.5. Real Data Does Not Live in the Image

Database volumes, uploaded files, queue state, object stores, and caches have independent lifecycles. A command like:

```bash
# Control illustration only: do not execute without review.
docker compose up -d --no-build
```

may recreate containers, but does not automatically restore or migrate data. Especially **never add `docker compose down -v`** into deploy/rollback scripts to "ensure a clean environment"; it can delete project named volumes per behavior/flags and cause data loss.

## 15. Recovery and Rollback: Prepare Before Entering Production

A pinned image digest enables reverting code, yet **recovery must cover artifact availability, config, storage, database, and traffic**.

### 15.1. Four Often-Confused Rollback Levels

| Level | Example | What Is Restored? | What Is Not Automatically Restored? |
|---|---|---|---|
| Traffic rollback | Canary 10% shifted back to old pool | Request routing | Schema, written data |
| Container/image rollback | Deploy previous-approved digest A | Program/code/dependencies in image | Volumes/data/config/secrets |
| Configuration rollback | Revert to previous config revision | Runtime flags/endpoints/configs | Image and data may have changed |
| Data recovery | Point-in-time restore, WAL/event replay | Data state at recovery point | Does not restore app image/secrets/network |

During an incident, identify **which layer** is broken. Do not restore a database from an old backup if the bug is simply an HTTP route defect with no data corruption; restoring can erase valid post-backup transactions.

### 15.2. Preconditions Before Allowing Image Rollback

- Previous-approved `repo@digest` **is still pullable** from the registry or a trusted mirror.
- Signatures/provenance or release evidence for the old digest remain intact and policy-compliant.
- DB schema/message formats/configs after deploying B remain compatible with A.
- No security issue has caused A to be revoked and **disallowed from running**.
- Service state/volumes were not altered in ways A cannot read.
- A rollback controller/owner exists, with post-rollback verification via monitoring and business checks.

If any condition fails, you may need a **forward fix**, an isolated recovery environment, or a DB restore per incident plan rather than blindly reverting to image A.

### 15.3. Rollback with Compose

On a managed Compose deployment, revert **only `RELEASE_IMAGE`** to the previous-approved digest (and roll back compatible config if needed), verify the effective model, and deploy:

```bash
# Template: rollback.env holds the old approved digest and compatible config.
docker compose --project-name shop-prod \
  --env-file rollback.env -f compose.yaml config --images

docker compose --project-name shop-prod \
  --env-file rollback.env -f compose.yaml pull

docker compose --project-name shop-prod \
  --env-file rollback.env -f compose.yaml up -d --no-build
```

This is a **side-effecting operation** on production; it requires change/incident approval, backups, and volume lifecycle awareness. For downtime-sensitive production services, consider external load balancers/blue-green/traffic switches beyond Compose.

### 15.4. Rollback with Swarm

Swarm provides `docker service rollback` and update policies, but you must verify task states and the service spec. Explicitly re-applying the previous-approved `--image repo@digest` per runbook can also be used if rollback history is unsuitable.

Specifically, a rollback reported as "succeeded" at task level **does not prove** the database is healthy. After rollback, verify business reads/writes, error rates, transaction consistency, and security posture.

### 15.5. Rollback Is Not Registry Recovery

A registry digest entry may exist while blob layers were deleted by retention/GC or an access token expired. A DR check must **actually pull the artifact** into an authorized recovery environment (or via mirror) and verify the platform—not merely see a link in a release record.

Retain artifacts and build provenance sufficiently long, maintain registry replication/mirrors across fault domains, and establish registry credential rotation procedures. Never rely on "rebuild from Git source" as the **primary rollback path**, as it can yield artifacts differing from what was tested.

## 16. Disaster Recovery: Rebuilding an Environment with Approved Artifacts

In a host/region loss incident, the goal is **restoring the exact application** along with data and config under control—not hurriedly building a `latest` image from arbitrary source.

### 16.1. Six Components to Restore Separately

```mermaid
flowchart TB
  DR["DR / recovery environment"] --> I["Image repo@digest<br/>registry/mirror with retention"]
  DR --> C["Deployment config<br/>Compose/Stack/IaC revision"]
  DR --> S["Secrets and identities<br/>KMS/secret manager/CA"]
  DR --> D["Application data<br/>DB backup/WAL/volumes/object store"]
  DR --> N["Network and infra<br/>DNS, ports, firewall, TLS"]
  DR --> P["Policies/observability<br/>IAM, monitoring, audit"]
```

All six parts have independent sources of truth. Having the image digest without encryption keys, DB backups, or network/IAM can block service recovery. Having the volume without a compatible runtime artifact can render schema and data unreadable.

### 16.2. Sample Recovery Sequence

1. **Triage:** Determine incident scope, data impact, and whether any old writers remain active.
2. **Select restore point:** Pick the latest known-good backup/WAL/checkpoint meeting policy RPO.
3. **Select approved release:** `repo@digest` + platform + config revision compatible with the restore point.
4. **Ensure artifact availability:** Pull from registry/mirror/air-gap archive, verifying digest + signatures/provenance per policy.
5. **Provision infra:** Host/cluster with compatible Docker Engine/platform, storage, TLS/networking, IAM, and registry pull access.
6. **Restore data:** Use database-/storage-aware procedures; never treat a Docker image as a database backup.
7. **Provision secrets:** Retrieve credentials/certificates from the secret issuer; rotate if the incident involves compromise.
8. **Deploy by digest:** Never rebuild source ad hoc on the recovery host; if the artifact was lost, a rebuild must go through as a **newly verified release**.
9. **Verify:** Startup, health, endpoints, data identity, transaction checks, IAM, and negative security tests.
10. **Cutover:** Shift traffic per change/incident process and monitor, ensuring no dual writers.
11. **Measure:** Record actual RPO/RTO and audit trail.
12. **Postmortem:** Identify why artifacts/registry/data/config were unavailable and improve retention/replication.

### 16.3. Identical Image Digest Does Not Guarantee Restore on a New Platform

If the recovery host has a different CPU architecture or base OS/kernel/runtime constraints, the index digest must contain a matching platform manifest and the app must be tested on that platform. Having a multi-arch image **does not mean** both builds behave 100% identically.

Check compatibility for:

- `linux/amd64` / `linux/arm64` and architecture-specific native libraries.
- Docker Engine version, rootless/rootful, seccomp/LSM/capabilities.
- File ownership/mount permissions and container writable directories.
- External dependencies, database/image major versions.
- CA trust, TLS endpoints, DNS, and time synchronization.

If DR only has an amd64 `docker save` archive while the new host is arm64, even a successful `image load` on another client will not make the service run properly. Ensure **artifact platform availability** before an incident happens.

### 16.4. Registry Mirrors Are Redundancy, Not a Substitute for Verification

A registry mirror/copy can keep artifacts available during primary registry outages, but you must verify **mirror `repository@digest`, platform descriptors, provenance/signatures, and permissions**. For copies that rewrite manifests/indexes, map and verify source and mirror digests under release policy.

Never let the system fall back automatically to `registry.example.com/shop/api:latest` when an approved digest fails to pull; doing so **bypasses all release assurance**.

### 16.5. Rehearsing Recovery Periodically

A DR drill should prove:

```text
From a clean environment:
  ✓ pull approved/previous-approved digest
  ✓ verify required signatures + SBOM/provenance
  ✓ restore environment-specific config/secrets
  ✓ restore consistent app/database backup
  ✓ run the app on the standby platform
  ✓ business read/write transactions succeed
  ✓ no old writer receives unintended traffic
  ✓ meet RTO/RPO with no data leakage
```

Merely "seeing the image tag in the registry UI" or "`docker ps` Up" does not prove recoverability.

## 17. Lab A — Build One Image, Run with Two Different Configurations

This lab demonstrates **not rebuilding across environments**, entirely locally, with no registry account, secrets, or production network required. It **does not prove** registry manifest digests; that is covered in a separate lab.

### 17.1. Safety Conditions

- Use an authorized test Docker Engine, **never production**.
- Ability to use/pull `busybox:1.36`.
- Files created inside a **new directory you own**, without overwriting another project's Dockerfile/files.
- Do not mount host `/`, the Docker socket, publish ports, or run privileged containers.

Run preflight:

```bash
docker context show
docker version
docker image ls busybox
```

If Docker context points to a remote/production daemon, switch back to an **approved lab daemon** before proceeding.

### 17.2. Create a Minimal App

In a new directory `promote02-lab/`, create `app.sh`:

```sh
#!/bin/sh
set -eu

printf 'artifact_code=release-hello-v1\n'
printf 'runtime_environment=%s\n' "${APP_ENV:?APP_ENV_required}"
printf 'runtime_message=%s\n' "${PUBLIC_MESSAGE:-default}"
```

This script **prints only dummy strings**, performs no disk writes, uses no real tokens, and has no network I/O.

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM busybox:1.36
COPY --chmod=0755 app.sh /usr/local/bin/app.sh
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app.sh"]
```

`COPY --chmod` requires a Dockerfile frontend supporting that syntax. BusyBox here is a base image; in production, pin the base digest via a dedicated update process.

### 17.3. Build **Exactly Once**

```bash
# Only on the lab daemon and inside the directory with the newly created Dockerfile/app.sh.
docker build --tag promote02:lab .

# Record the local image ID as evidence for this offline exercise.
docker image inspect promote02:lab --format '{{.Id}}'
```

In this lab, `.Id` is the local image/config identity. It **must not be called a registry manifest digest**, because the image has not been pushed. Do not pretend to have `repo@sha256:` when no registry exists.

### 17.4. Run the Same Image in Two Simulated Environments

```bash
# DEV
docker run --rm \
  --env APP_ENV=dev \
  --env PUBLIC_MESSAGE=hello-dev \
  promote02:lab

# STAGING — uses the exact same promote02:lab image, no rebuild.
docker run --rm \
  --env APP_ENV=staging \
  --env PUBLIC_MESSAGE=hello-staging \
  promote02:lab

# Verify local image ID remains a single value:
docker image inspect promote02:lab --format '{{.Id}}'
```

Expected output:

```text
artifact_code=release-hello-v1
runtime_environment=dev
runtime_message=hello-dev

artifact_code=release-hello-v1
runtime_environment=staging
runtime_message=hello-staging
```

`artifact_code` is identical because **the script inside the image did not change**; `runtime_environment` and `runtime_message` differ because `--env` flags are passed to the process. Container IDs will differ on each `docker run --rm`; that does not mean the image code was rebuilt.

### 17.5. An Anti-Pattern Thought Experiment (Analysis Only)

If you edit `app.sh` after building **without rebuilding**, `docker run promote02:lab` continues running the old image's code. If someone runs `docker build -t promote02:lab .` again, the local tag can point to a different image and `.Id` changes.

This demonstrates **tags are not immutable** and a production deployment requires a registry-verified **manifest digest**. Never use `promote02:lab` tags as a production standard.

### 17.6. Cleanup

Because the containers ran with `--rm`, they are removed automatically after exiting. The `promote02:lab` image remains; once confirmed it was created by you for the lab and has no remaining references:

```bash
# Consider only after verifying ownership:
# docker image rm promote02:lab
```

Never run `docker system prune -a`, and never delete other people's volumes or host directories to clean up a lab.

## 18. Lab B — Verifying Manifest Digests and Simulating Approval

This exercise focuses on **registry-level evidence**, without requiring you to push a new image if you do not have a test registry. It can be completed as a **release record analysis** or practiced against an organizational image you are authorized to pull.

### 18.1. Part A: Distinguishing Three Types of Identifiers

Given the following illustrative values:

```text
Git commit:       4e82b1...
Tag:              registry.example.com/shop/api:1.4.2
Index digest:     sha256:AAA... (symbolic, not a real SHA-256)
Platform digest:  sha256:BBB... (linux/amd64, symbolic)
Image config ID:  sha256:CCC... (local image ID, symbolic)
```

Identify:

1. Which field identifies the source revision?
2. Which field is a **name that can be overwritten**?
3. Which field pins the **multi-platform artifact via the registry**?
4. Which field specifies the image manifest for a **single architecture**?
5. Which field can appear in `docker image inspect --format '{{.Id}}'` on an amd64 Engine?
6. Why might `docker image inspect` on an arm64 Engine not display `sha256:CCC...` even though both pull from `Index digest: sha256:AAA...`?

**Reference answers:** (1) Git commit `4e82b1...`; (2) Tag `:1.4.2`; (3) Index digest `sha256:AAA...`; (4) Platform digest `sha256:BBB...`; (5) Image config ID `sha256:CCC...`; (6) Because arm64 selects the arm64 manifest and its corresponding image configuration object rather than amd64's.

### 18.2. Part B: Read-Only Inspection of an Authorized Image

If you have an approved image `AUTHORIZED_IMAGE_REF` in your lab/company environment (replace with a real reference):

```bash
# Read-only; does not deploy or modify services.
docker buildx imagetools inspect "$AUTHORIZED_IMAGE_REF"
```

Record:

- Top-level manifest/index digest.
- Media type (single manifest or OCI/Docker multi-platform index).
- Listed `OS/Architecture` platforms.
- Whether `unknown/unknown` entries represent attestations if present.

**Do not fabricate digests** or run `imagetools inspect` against unauthorized private repositories.

### 18.3. Part C: Simulated Approval Decision

Suppose a release record shows:

```text
Candidate index digest: sha256:<DIGEST_A>
Tests run on:           linux/amd64 (staging)
Production nodes:       linux/arm64
SBOM/Scan:              PASS on linux/amd64; NOT RUN on linux/arm64
Signature:              VERIFIED for index digest A
```

Question: **Should production promotion be approved?**

Reasoned answer: **Not yet (HOLD)** until the arm64 variant in index digest A is verified present, tested, and scanned per release policy. Do not rebuild an arm64-only image separately and slap the same tag on it to bypass the gate.

## 19. Lab C — Promoting the Same Image Between Two Local Compose Projects

This exercise uses the `promote02:lab` image built in Lab A with **two separate Compose projects**, without rebuilding during promotion.

### 19.1. Create `compose.yaml` Without `build:`

In `promote02-lab/`, create `compose.yaml`:

```yaml
services:
  app:
    image: ${RELEASE_IMAGE:?RELEASE_IMAGE_is_required}
    environment:
      APP_ENV: ${APP_ENV:?APP_ENV_is_required}
      PUBLIC_MESSAGE: ${PUBLIC_MESSAGE:-default}
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
```

Note that `compose.yaml` contains **no `build:` block**. The `${RELEASE_IMAGE:?}` guard causes Compose to error out if someone forgets to specify the image reference.

Create `dev.env`:

```dotenv
RELEASE_IMAGE=promote02:lab
APP_ENV=dev
PUBLIC_MESSAGE=from-dev-config
```

Create `staging.env`:

```dotenv
RELEASE_IMAGE=promote02:lab
APP_ENV=staging
PUBLIC_MESSAGE=from-staging-config
```

Do not put real credentials in these files. For production, replace `RELEASE_IMAGE` with an **approved `repo@digest`**, never the local tag `promote02:lab`.

### 19.2. Check the Effective Image Before Running

```bash
docker compose --project-name promote02-dev \
  --env-file dev.env -f compose.yaml config --images

docker compose --project-name promote02-staging \
  --env-file staging.env -f compose.yaml config --images
```

Both image list outputs are expected to contain `promote02:lab`. In this lab, also compare the local ID:

```bash
docker image inspect promote02:lab --format '{{.Id}}'
```

There is no new build step between the two environments. Because both run on the same lab daemon, a local image ID suffices to illustrate **reusing the artifact**; do not use it to claim production registry digest pinning.

### 19.3. Run Test Tasks with Separate Configs

```bash
docker compose --project-name promote02-dev \
  --env-file dev.env -f compose.yaml run --rm app

docker compose --project-name promote02-staging \
  --env-file staging.env -f compose.yaml run --rm app
```

Expected:

```text
Dev:     artifact_code=release-hello-v1; runtime_environment=dev
Staging: artifact_code=release-hello-v1; runtime_environment=staging
```

Note: the service container exits immediately because the program only prints text; `docker compose run --rm` fits this one-shot demo better than `up -d`. **Do not assume** long-running production apps should be deployed with `run`—they need their own service lifecycle/healthchecks.

### 19.4. What This Lab Proves — and Does Not Prove

This lab proves:

- The same local image is used in two Compose projects.
- Different runtime configurations **do not require rebuilding**.
- Deployment Compose YAML does not need a `build:` section.
- Container instances have different IDs while sharing the same local image ID.

This lab **does not prove**:

- Unchanged registry manifest digests across remote hosts.
- Verified build provenance/signatures or SBOM presence.
- Identical application data across backends.
- Absence of privilege/security drift in production deployments.
- Safe rollback after DB migrations.

For production use, replace the local tag with registry `repo@digest` and add release gates, security controls, backups, healthchecks, and a rollback runbook.

### 19.5. Intentional Lab Cleanup

With `run --rm`, each command's container is removed upon exit. You can keep `compose.yaml` and env files as examples. If any leftover resources exist, delete them only after checking `docker context show`, `docker compose ... ps -a`, and labels/owners; **do not** run `docker compose down -v` or global prunes for a lab without stateful volumes.

## 20. CI/CD Blueprint: Build Once and Enforce Release Gates

A trustworthy pipeline separates the **build job** from **promotion/deployment jobs**. More important than the CI provider's name are the **input/output flow** and **conditions that must pass before promotion**.

### 20.1. Stage Pattern

```mermaid
flowchart TD
  SRC["Reviewed merge<br/>fixed Git SHA"] --> BUILD["Trusted Buildx job<br/>push candidate"]
  BUILD --> DIG["Registry digest + platforms<br/>release candidate record"]
  DIG --> SCAN["SBOM + provenance + signatures<br/>scan + verify"]
  SCAN --> TEST["Deploy TEST/STAGING<br/>by digest; run tests"]
  TEST --> GATE{"Policy + human approval<br/>passed?"}
  GATE -- "No" --> REJ["Reject; build new candidate<br/>if artifact needs changes"]
  GATE -- "Yes" --> PROM["Promote approved digest<br/>no rebuild"]
  PROM --> PROD["PROD rollout + canary<br/>and app-level verification"]
  PROD --> MON{"SLO, data, security pass?"}
  MON -- "Yes" --> DONE["Record deployed digest + audit"]
  MON -- "No" --> IR["Rollback/forward fix/recovery<br/>per runbook with backup"]
```

### 20.2. Separating Jobs via Input/Output Contracts

| Job | Inputs | Mandatory Outputs |
|---|---|---|
| `build` | Reviewed Git SHA, Dockerfile, lockfiles, trusted builder | Candidate registry ref and manifest/index digest |
| `verify` | Candidate digest + trust policy | Scan, SBOM, provenance/signature results, platform checks |
| `test-staging` | **Candidate `repo@digest`** + staging config revision | Test report including image digest, environment, and results |
| `approve` | Release record + gates + change window | Approved immutable release ID/digest |
| `promote` | Approved digest and source/destination registries | Verified destination ref/digest (if copied) |
| `deploy-prod` | Approved `repo@digest` + prod config revision | Deploy/change event + actual running image evidence |
| `verify-prod` | Running digest + SLO/DB safety checks | Go/no-go, canary progression, or rollback decision |
| `archive` | Redacted release record, logs, and metadata | Retained artifacts + rollback/DR traceability |

**Invariant to maintain:** The `test-staging`, `promote`, and `deploy-prod` jobs **never invoke `docker build` for that artifact**. If signature/scan checks fail, the release is blocked; if source/build inputs change, restart at `build` to produce a **new digest**.

### 20.3. Policy Gate Pseudocode

This is **descriptive logic**, not a directly executable workflow file:

```text
INPUT: release_record, target_environment

assert release_record.git_sha is reviewed
assert release_record.image_ref contains @sha256:
assert registry_lookup(release_record.image_ref) matches recorded digest
assert all required platforms are available
assert signature/trust identity verification passes
assert provenance subject == candidate digest
assert SBOM/scan policy passes or exception is valid
assert tests ran against the candidate digest
assert destination digest mapping is verified when copied
assert target_environment is approved and config revision is reviewed
assert database compatibility, backup and rollback preflight pass

ALLOW deployment of exactly approved image reference.
DENY arbitrary tag/rebuild/unknown digest.
```

In real systems, policy enforcement must handle identity authentication, TOCTOU/tag-race prevention, logging, timeouts, retries, and fail-closed behavior. The assertions above **illustrate invariants**; never run `grep sha256` and consider a pipeline secure.

### 20.4. Rebuild Only When Creating a New Release

Rebuilding is warranted for:

- A new security patch or base image update.
- A post-deploy code hotfix.
- Adding a target architecture or fixing an ABI issue.
- Fixing a Dockerfile, file copy mode, or entrypoint.
- A toolchain supply-chain flaw where the old candidate is revoked.

In those cases, produce a **new release candidate**, new digest, new provenance, and new scans/tests/approval. Never overwrite previously approved tags/digests in a way that makes before and after indistinguishable in the audit trail.

## 21. Real-World Scenarios When Release Drift Occurs or Recovery Fails

### 21.1. Case A — Same Tag `v2.5`, Staging and Production Run Two Different Digests

**Symptom:** Staging passes, production fails immediately on deploy, yet both list `api:v2.5`.

**Likely cause:** Tag `v2.5` was overwritten between pulls, or two registries hold different manifests. **Remediation:** Inspect actual `repo@digest` at both locations and compare against the release record/registry audit. If they differ, do not blame config/DB before resolving artifact identity.

**Design fix:** Enable tag immutability if supported and deploy by digest. If production's digest was never tested/approved, halt promotion and send the candidate back through the gates.

### 21.2. Case B — CI Builds a Second Time in Production from the Same Git Commit

**Symptom:** The `deploy_prod` pipeline stage runs `docker build` and `docker push` again from the commit tested in staging. Image ID/digest changes.

**Cause:** Build inputs such as base tags, dependency repositories, timestamps, toolchains, or platforms changed. **Fix:** Separate build jobs from deploy jobs, record the approved digest after push, and have production only `pull repo@digest`. If verifying reproducibility, run it in an **independent audit job** rather than replacing the approved candidate with the audit rebuild.

### 21.3. Case C — `:latest` Causes Two Hosts to Run Different Code

**Symptom:** Docker daemon A pulled `:latest` this morning, daemon B pulled this afternoon; the tag changed. One host has cached old layers, the other has the new image.

**Explanation:** Tags resolve per pull time and cache policy. `docker run ...:latest` does not guarantee identical bytes everywhere. Use explicit `repo@sha256:...`, check registry/index/platforms, and capture deploy evidence. Do not fix by running `docker image prune -a` in production; that is destructive and creates no artifact assurance.

### 21.4. Case D — `amd64` Host Runs Fine, `arm64` Host Reports `no matching manifest`

**Symptom:** The release index only has `linux/amd64`, while production workers are `linux/arm64`.

**Remediation:** Check `docker buildx imagetools inspect repo@digest` and the tested matrix. Publish a **new multi-platform candidate** in CI and re-sign/scan/test it. Never build for the other architecture directly on the arm64 production host under the same tag to bypass approval.

### 21.5. Case E — Mirror Registry Has the Same Tag but a Different Digest

**Symptom:** Source `api:1.4.2` has index digest A, while target `api:1.4.2` has digest B after copy. Someone claims "it's still the same image because the name matches."

**Investigation:** Check media types/index/platforms, whether the copy tool converted/recompressed or single-platform pulled/pushed, whether signatures/SBOM survived, and whether layers/config are equivalent under policy. Log the **source → destination mapping** in the release record and require approval for the target digest. Never treat A's signature as valid for B.

### 21.6. Case F — Production Pull Fails with `manifest unknown`

**Symptom:** Redeploying approved digest A two months later fails because registry retention/cleanup deleted the manifest.

**Avoid:** Rebuilding A from Git, calling it a "rollback to the old version," and deploying without testing. **Do:** Check mirrors/backups/artifact retention and restore the exact digest/platform if available. If no verified artifact remains, cut a new release through CI and document the recovery limitation. Update registry retention to prevent recurrence.

### 21.7. Case G — `unauthorized` When Pulling a Private Image

**Symptom:** A production host/Swarm worker cannot pull the digest even though the manifest exists in the registry.

**Cause:** Expired credentials, missing `pull` scope, repository access policy, differing registry TLS/CA, or network firewall. **Fix:** Repair the machine identity/least-privilege pull access; never run `docker login` with a privileged personal account inside production scripts or disable registry authentication.

### 21.8. Case H — Approved Image Fails Signature Verification at Destination Registry

**Symptom:** Registry transfer altered the manifest digest or omitted OCI referrers, so signature verification reports subject not found.

**Remediation:** Inspect source/destination media types/digests, copy method, and OCI artifacts/attestations. Re-verify/re-attest or re-sign the destination subject via a trusted promotion authority when policy permits. Never disable signature verification for a deadline.

### 21.9. Case I — Staging Passes, Production Secret Fails

**Symptom:** Same digest, yet the production API returns 401 when calling the DB/third party. Staging used a different secret.

**Analysis:** This is **runtime secret/config/IAM drift**, not a reason to rebuild the image. Check secret issuer/version, DB roles, endpoints, TLS trust, token expiration, and app config paths. Never print secrets to logs to compare them; use permitted metadata/fingerprints and rotate per policy.

### 21.10. Case J — Image Rollback After Failed DB Migration

**Symptom:** B upgrades schema to version 11; rolling back to A fails because A only supports version 10.

**Fix:** Check compatibility matrices before rollout, use expand–contract migrations, maintain backups/PITR, and consider a forward fix instead of a restore that wipes valid data. Never run a database restore just to fit an old image if recent transactions must be preserved.

### 21.11. Case K — A Feature Flag Change Causes a Bug Despite Unchanged Digest

**Symptom:** Image A is unchanged, yet production enables a feature flag untested in staging and triggers a payment bug.

**Analysis:** Same digest **does not prove** identical runtime behavior. Flag rollouts are release/config changes with their own gates, audits, and negative tests. Rolling back the config may be the right fix rather than rolling back the image. Never hide config changes by claiming "the code didn't change so there was no release."

### 21.12. Case L — Compose Rebuilds Because an Override Contains `build:`

**Symptom:** The base Compose file uses only `image: repo@digest`, yet an override file or script adds `build:` and runs `docker compose up --build`.

**Analysis:** The effective Compose model differs from the base file; the pipeline violated the build-once invariant. Inspect all `-f` files/variables via `docker compose config` in an authorized environment; enforce deployment-only manifests, `config --images`, and `up --no-build`. Never rely on grepping one YAML file to declare safety.

### 21.13. Case M — Swarm `service ps` Shows Both Old and New Tasks

**Symptom:** Desired service digest is B, yet during rolling update some requests still reach image A tasks.

**Explanation:** Rollout has not converged yet, or the service update paused/rolled back. `service inspect` shows desired image, not proof that all active tasks run B. Check `service ps --no-trunc`, task errors, and actual worker inspects, plus canary/compatibility behavior. Never declare production "running B" from a single spec line.

### 21.14. Case N — Image Changed, Yet Docker Desktop/Remote Host Uses a Different Volume

**Symptom:** Staging starts the new image cleanly; production reports data "missing" after redeploy.

**Likely cause:** Compose project name, volume name, bind source, remote host, or Swarm node changed; the app initialized empty state. Image digests do not carry database data. Check `.Mounts`, volume identity, DB migrations/backups; **never run `down -v`, `volume prune`, or delete the old volume** before verifying.

### 21.15. Case O — Previous Release Has a Critical CVE

**Symptom:** Canary B fails and the team wants to roll back to A, yet A was recently flagged as unsafe under vulnerability policy.

**Decision process:** Weigh incident severity, exploitability, mitigations, data compatibility, and business continuity. A forward fix or hotpatch via a **new build/new digest** and emergency gates may be needed; never deploy A by default just because it has a `previous-approved` record. Risk acceptance/exceptions require an owner and audit.

### 21.16. Case P — Signed Image from an Untrusted Source

**Symptom:** Image digest A carries a signature, yet the signer is a local developer key outside trust policy or provenance is unlinked to trusted CI.

**Analysis:** A signature is only meaningful once you verify **who signed it, whether the key/identity is trusted, that the signature subject matches the exact digest, and which policy permits it**. Never equate "has a signature" with "approved for production." Enforce trusted builder identities and release approval.

### 21.17. Case Q — `docker save` Archive in Air-Gap Lacks Provenance

**Symptom:** An offline host loads an image tar, yet cannot prove the original registry's index digest/attestations.

**Fix:** Export/import an **OCI artifact bundle or supplemental verification package** containing checksums, manifests/platforms, provenance/signatures, and verify post-import. If targeting an internal private registry, verify `repo@digest` there. Never claim "exact image promoted" solely from an archive filename.

### 21.18. Case R — Docker Engine Pulls Image Successfully, Yet App Fails to Start

**Symptom:** Manifest digest is right, yet the app crashes on startup with `permission denied`, `exec format error`, or missing required config.

**Analysis:** Artifact identity is valid, yet the image may be incompatible with **runtime UID/GID, architecture, volume mounts, read-only rootfs, host LSM, or secrets**. Inspect `.Config.Image`, local image platform, `.Mounts`, user/capabilities, logs, and Dockerfile build context. Never rebuild in production; fix valid config or release a new candidate via CI if the bug resides in the image.

## 22. Quick Diagnostic Table for Promotion/Rollback

| Symptom | Priority Check | Action |
|---|---|---|
| `latest` runs different code across hosts | Registry tag→digest at each pull time | Pin releases by digest |
| Same commit, different digests | Base/deps/args/platform/builder differences | Do not rebuild per env; capture original candidate |
| Digest not found | Registry retention, right repo, permissions | Mirror/restore artifact; do not fake with tag |
| Pull returns 401/403 | Identity/scope/token/TLS policy | Scoped read credentials, rotate/revoke |
| No manifest for arm64 | Image index/platform list | New tested multi-platform candidate |
| Destination digest differs from source | Manifest rewrite/recompression/copy behavior | Verify mapping and attestations |
| Signature verification fails | Trust root, subject digest, copied refs | Reject/repair trusted evidence |
| Missing SBOM | Builder/registry attestation support | Add artifact evidence/gate |
| Compose rebuilds | `build:`/`up --build`/overrides | Deployment-only manifest + `--no-build` |
| Wrong Compose image | Interpolation/`--env-file`/project configs | `config --images` and release ref check |
| Swarm tasks run mixed versions | Rolling update state, task errors | `service ps`/worker inspect |
| Service Running but API fails | Secrets/DB/mounts/health/application | Business smoke + env parity checks |
| Prod fails only after migration | DB schema/version | Compatibility/backup/forward fix |
| Rollback A cannot be pulled | Registry GC/retention | Artifact retention/mirror/DR procedure |
| Config rollback fixes the issue | Feature flags/environment vars | Roll back config, do not rebuild code |
| Old image has critical CVE | Security exception policy | Risk review/new approved candidate |
| DR host platform differs | Index/platform/backend compatibility | Test multi-arch DR before incidents |
| Staging passes, prod data empty | Volume source/project/remote node | Inspect storage identity; do not prune |
| Release record has digest A, app runs B | Runtime deployment drift | Reconcile desired/actual + policy enforcement |
| Right Git commit, wrong image | Unauthorized rebuild/tag overwrite | Audit CI/registry release provenance |

### 22.1. Read-Only Sequence Before Making Changes

```bash
# 1. Verify the right Docker Engine/context.
docker context show
docker version

# 2. Check the release ref in the Compose model.
docker compose --env-file staging.env -f compose.yaml config --images

# 3. Inspect the release manifest in the registry if authorized.
docker buildx imagetools inspect REPOSITORY_AT_DIGEST

# 4. If inspecting a specific container:
docker container inspect CONTAINER_ID \
  --format 'Declared={{.Config.Image}} LocalID={{.Image}}'
```

`REPOSITORY_AT_DIGEST` and `CONTAINER_ID` are placeholders. If `docker compose ... config --images` needs credentials from an env-file, never post raw env-file/config output to a public issue. For Swarm, use `service inspect/ps` and node-specific inspects rather than assuming the manager holds all worker containers.

### 22.2. Decision Flowchart

```mermaid
flowchart TD
  A["Deploy/rollback differs from expected"] --> B{"Running image digest<br/>matches release record?"}
  B -- "No" --> C["Tag drift / wrong registry / wrong config<br/>or rollout not converged"]
  B -- "Yes" --> D{"Matching platform/manifest<br/>available?"}
  D -- "No" --> E["New multi-platform candidate from CI"]
  D -- "Yes" --> F{"Image supply-chain<br/>evidence verified?"}
  F -- "No" --> G["Stop promotion, check provenance/signature/SBOM"]
  F -- "Yes" --> H{"Runtime config + data<br/>compatible?"}
  H -- "No" --> I["Secrets, DB schema, volume,<br/>env parity/feature flags"]
  H -- "Yes" --> J["Health/business smoke, SLO,<br/>security negative tests"]
  C --> K["Fix at the right layer,<br/>no ad-hoc rebuilds"]
  E --> K
  G --> K
  I --> K
  J --> L["Reconcile actual state and audit"]
```

## 23. Runbook for Promoting an Approved Image from Staging to Production

This is a **general operational procedure**, not a directly executable script. Production-changing steps must follow your organization's owners, maintenance windows, release approvals, and incident processes.

### 23.1. Preflight: Artifact and Dependencies

1. **Identify release owner and scope:** Service scope, environment, service SLO, rollout strategy.
2. **Lock release ID:** Reviewed Git SHA, `image repository@digest`, platforms, CI run.
3. **Verify registry:** Manifest/index pullable, no tag drift, valid mirror/retention.
4. **Verify supply chain:** Signature identity, provenance/SBOM, valid scan policy/exceptions.
5. **Verify test evidence:** Tests ran **on the exact digest**; staging recorded the running image ref.
6. **Verify config:** Deployment config revision, secret references, DB endpoints, networking, resource limits, user/mount policies.
7. **Verify DB schema:** A/B compatibility, migration sequence, backup/PITR, rollback/forward-fix decision tree.
8. **Check platform:** CPU architecture, base image/ABI, daemon/security policies/volume drivers.
9. **Identify previous-approved artifact:** Old `repo@digest` still pullable with valid trust evidence.
10. **Designate rollback/data recovery owner:** Clear conditions for rollback/stop rollout and go/no-go criteria.

If any mandatory condition fails, choose **hold release**—never rebuild spontaneously in production to bypass a gate.

### 23.2. Controlled Deployment Execution

```text
Trusted deployer receives approved release record
    ↓
Render deployment spec with exact repo@digest + config revision
    ↓
Validate image references and security/IAM policies
    ↓
Pull/resolve from authorized registry
    ↓
Canary/rolling/blue-green (platform-dependent)
    ↓
Monitor actual task/container image references
    ↓
Smoke + business read/write + security negative tests
    ↓
Approve continuing rollout or execute rollback/forward-fix plan
```

With Compose, ensure no build stage exists in the deployment manifest and pass `--no-build`. With Swarm, check rolling tasks and platform placement. In multi-node setups, verify registry credentials on workers and volume/shared storage access—not just on the manager.

### 23.3. Post-Deploy Verification

| Verification | PASS Criteria |
|---|---|
| Image identity | Desired/actual runtime matches approved digest and platform |
| Config identity | Exact production config revision, no test credentials |
| Secret delivery | Right secret provider/version, no plaintext printed |
| Startup | App started and healthcheck passed |
| Readiness | Endpoints serve real requests per role |
| Business smoke | Minimal test workflow passes with permitted/dummy data |
| Database | Schema/replication/read-write consistency intact |
| Volumes | Right data source, no empty volume created by mistake |
| Security | No privileged mode, open Docker socket, or debug endpoints |
| Observability | Error rate/latency/resource saturation/logging healthy |
| Rollout | No stale tasks remaining if rollout expected to converge |
| Recovery | Previous digest/backup/rollback path remains usable |
| Audit | Release ID/digest/config version/approver/timestamp logged |

A container showing `Up` with the right digest **is not PASS** if the database bootstrapped an empty volume or production secrets are wrong.

### 23.4. Stop Conditions and Rollback Decision

Halt rollout if:

- Runtime image reference does not match the approved digest.
- Mandatory signature/provenance verification fails.
- Migration/compatibility preflight fails.
- Canary breaches error/SLO thresholds or business invariants fail.
- Loss of volume/dataset access, data divergence, or dual-writer detected.
- Credential exposure or policy bypass occurs.

After stopping, decide:

```text
New code bug, DB/config compatible with A?   → image/traffic rollback may fit
Isolated config/feature-flag error?           → config rollback may suffice
DB migration incompatible with A?             → forward fix or approved recovery
Data corruption / lost commits?               → incident + DB/backup-specific recovery
Artifact cannot verify/pull?                  → restore trusted image or new candidate
```

**Never restore an old database automatically** as part of a routine image rollback. Database restores can erase valid writes made since the backup and require a separate incident procedure.

### 23.5. Release Evidence and Long-Term Observability

After deployment, store:

- Exact source/destination `repository@digest`.
- Environment + config revision + secret reference versions (no plaintext).
- Actual platform-specific manifests run if multi-arch.
- Policy-verified CI/test/provenance/signature/scan records.
- Rollout/canary/traffic switch timestamps, owners, and decisions.
- Database migration schema version and backup checkpoint.
- Post-deploy metrics and incident/rollback events.

When an audit asks "what ran in production that day?", you can answer with **digest + config/data context**, not just "tag `stable`."

## 24. Applied Exercises and Self-Assessment

### Exercise A — Why Do Two Builds from the Same Git Commit Produce Different Images?

Two jobs use the exact same Git SHA:

```text
staging build:    FROM node:22-alpine, npm install, TAG=1.2.3
production build: FROM node:22-alpine, npm install, TAG=1.2.3
```

Why might the registry digests differ? List at least six build inputs that can change. Propose a workflow to **avoid rebuilding** in production and store digest-bound CI evidence.

### Exercise B — Tags Can Move, What About Digests?

Day 1: `registry.example.com/api:stable → sha256:AAA`. Day 2: the tag is updated to `sha256:BBB`. One production worker still has image A cached.

1. Is `:stable` an immutable identifier?
2. Does `repo@sha256:AAA` point to B after the tag moves?
3. What happens if the registry already deleted manifest A?
4. Which field should the release record store and why?

`AAA/BBB` are symbolic labels, not runnable digests.

### Exercise C — Distinguishing Three Hashes

A CLI returns:

```text
Source commit:    2a07f...
Registry digest:  sha256:<manifest-or-index>
Image inspect ID: sha256:<local-config>
```

Describe what each value means and verifies. Why shouldn't you copy `.Id` from an amd64 host into Compose `image: repo@sha256:...`?

### Exercise D — Multi-Platform Promotion

A release includes `linux/amd64` and `linux/arm64` under one index digest. Staging runs amd64, production runs arm64.

1. Can the two containers have identical local image IDs?
2. Which command inspects the platform list?
3. How should platform-specific binaries/native modules be tested?
4. If production lacks the arm64 manifest, is it acceptable to build directly on production using the old tag?
5. Which metadata must source/destination registries preserve when copying?

### Exercise E — Should `APP_ENV` Be Passed at Build Time?

A Dockerfile has:

```dockerfile
ARG APP_ENV
RUN cp "/app/config-${APP_ENV}.json" /app/config.json
```

The pipeline builds `APP_ENV=staging` and `APP_ENV=production` separately. Explain the build-once violation. Design an alternative using runtime environment/config files/secret managers while maintaining a single image digest.

### Exercise F — Compose Permitted Only to Pull Approved Releases

Design `compose.yaml` with `image: ${RELEASE_IMAGE:?}` and no `build:`. State:

1. The command to inspect the effective image list.
2. The command to pull by digest and run `--no-build`.
3. How to inspect the runtime container's image reference post-deploy.
4. Why project names and volumes must be managed independently from the image.
5. Why full `docker compose config` output may contain sensitive data.

### Exercise G — How Does Docker Stack Differ from Compose?

A team uses a Compose file with several modern keys and runs `docker stack deploy`. A few keys are ignored while tasks still deploy.

Distinguish `docker compose up` from `docker stack deploy`, inspecting `service inspect`, image digests, rolling update flags, secrets, and volume sources on workers. Why is seeing the right replica count in `service ls` insufficient?

### Exercise H — What Do Signatures and SBOMs Guarantee?

An image has manifest digest A, an SBOM, and a signature from an untrusted signer.

- What type of object does the digest verify?
- Does an SBOM prove there are no CVEs?
- Does a signature mean anything if the signer identity is outside the trust root?
- Must provenance subject/source revision still be checked?
- If copying the image changes the destination digest from A, what must happen to the signature and release record?

### Exercise I — Registry Transfer Changes the Digest

An image index in the build registry has digest A. After copying to the prod registry, the tool converts media types and the target digest is B. Release policy requires "the exact artifact tested in staging."

Outline how to prove or disprove equivalence: image manifests/configs/layers/platforms, referrers, signatures, source/destination mapping, and policy approval. When must B be treated as a **new artifact requiring testing/approval**?

### Exercise J — Rollback After Destructive Database Migration

Version B updates DB schema 10 to 11 by dropping a column that version A still requires. Canary B fails, and an operator wants to roll back to A using the old digest.

1. Why does rolling back to image A not restore schema 10?
2. If new transactions exist under schema 11, what is the risk of restoring a schema 10 backup?
3. What scenarios does expand–migrate–contract prevent?
4. When are forward fixes, manual reconciliation, or database PITR needed?

### Exercise K — Recovery When the Registry No Longer Has the Artifact

A production Docker host loses its disk. The release record holds `repo@sha256:AAA`, yet registry GC deleted manifest/layers A; the Git repository still has the source.

Identify the retention/DR gaps. Lay out the sequence to check registry mirrors/backups, verify artifacts, select recovery image/platform, and issue a new release candidate if the old artifact is gone. Why is rebuilding untested Git source not equivalent to restoring image A?

### Exercise L — One Image, Two Configs, Different Behavior

Staging and production share digest A. Staging sets `FEATURE_CHECKOUT_V2=false`, production sets `true`; production encounters payment errors.

Distinguish image drift from config drift. Propose policies for feature-flag rollouts, staging parity, canaries, and config rollbacks. Why does keeping the image digest unchanged still require integration/security testing?

### Exercise M — Swarm Rolling Update

Service `shop_api` has 3 replicas. During an update to B, `docker service inspect` shows digest B, yet `service ps` shows tasks from both A and B.

Explain desired state vs. actual tasks, how to verify the image on each worker, and rolling update/rollback conditions. Why is DB/API backward compatibility essential while two versions run concurrently?

### Exercise N — Reading a Release Record

A release record contains:

```text
Release ID: rel-104
Git SHA:    7f2c...
Image:      registry.example.com/app/api@sha256:<approved-index-digest>
Platforms:  linux/amd64, linux/arm64
Tests:      staging amd64 PASS
SBOM:       PASS
Signature:  PASS
Prod host:  linux/arm64
DB schema:  prod=12, app supports=11..13
```

Identify what evidence is missing before approving for arm64 production. Why does a staging amd64 test not prove native arm64 modules/behavior work properly? What else must be verified regarding signature identity/actual digest and environment config?

### Exercise O — Registry Credentials in Deployment

CI build has image push access; production runtime is allowed to pull. An operator wants to put the same registry admin token in both places for simplicity.

Analyze least privilege, rotation, blast radius, and audit. Design separate machine identities for CI builder, artifact promoter, and production puller; if using Swarm, note how registry auth is distributed to workers and secret-handling policies.

### Exercise P — Writing a Production Incident Runbook

After deploying digest B, the production API returns more 500s than normal. B was built once and passed staging. Propose at least ten steps:

1. Identify the actual running digest B and platform.
2. Inspect service/container rollout state.
3. Check configs/secrets/endpoints.
4. Check business tests and error metrics.
5. Check DB migrations/schema and latest valid transactions.
6. Check volumes and storage identity.
7. Decide between image/traffic/config rollback or forward fix.
8. Verify the previous-approved digest is still pullable.
9. Review data backups and compatibility before rollback.
10. Execute the change under control.
11. Verify positive/negative tests after the change.
12. Record the audit/postmortem and release record.

Why must you never run `docker build` directly on the production host to "quickly patch one line under the same tag"?

### Exercise Q — True/False Classification

| Statement | Assessment |
|---|---|
| "Two builds from the same Git commit must produce the same image digest." | **False** |
| "The `latest` tag is an immutable image identifier." | **False** |
| "A `repo@digest` reference prevents tag moves from changing the selected artifact." | **True** |
| "A local platform's Image ID always equals the registry index digest." | **False** |
| "A multi-platform index can resolve to different platform-specific images." | **True** |
| "Build-once eliminates the need for scanning, signing, testing, and approval." | **False** |
| "Build reproducibility and build-once are complementary controls." | **True** |
| "Same image digest means all three environments share the same DB data and secrets." | **False** |
| "Runtime config can differ while keeping the image digest unchanged." | **True** |
| "Copying to another registry always preserves the index digest and attestations." | **False** |
| "A signature on source A automatically validates a destination manifest B with a different digest." | **False** |
| "`docker compose up --no-build` can serve as a guardrail against unintended builds." | **True** |
| "`docker compose up` automatically schedules Swarm tasks across worker nodes." | **False** |
| "A Swarm service spec can show the new digest while tasks still run the old version." | **True** |
| "Image rollback automatically reverts database migrations and written transactions." | **False** |
| "Registry retention/mirroring matters for rollback/DR even with immutable digests." | **True** |
| "A CVE can be discovered post-release without the digest changing." | **True** |
| "`docker image save` of one platform automatically preserves all multi-arch attestations." | **False** |
| "A passing vulnerability scan guarantees an image has zero security risks." | **False** |
| "Promotion should store a release record linking image, config, data compatibility, and audit." | **True** |

### Self-Assessment Rubric

| Competency | Passing Evidence |
|---|---|
| Artifact identity | Distinguishes tag, image ID, manifest/index digest, platform |
| Build once | No rebuilding in staging/prod; single release candidate |
| CI/CD | Understands build→push→verify→test→approve→promote→deploy |
| Reproducibility | Pins base/deps/inputs and separates from promotion identity |
| Runtime config | Does not bake environment-specific secrets/DB endpoints into images |
| Compose | Uses digest-pinned images and `up --no-build` |
| Swarm | Understands service spec vs. running tasks, rolling/rollback limits |
| Multi-arch | Inspects index platforms and tests platform-specific runtime |
| Cross-registry | Does not assume digests/signatures survive copies unchanged |
| Security | Verifies signer/provenance/SBOM/scan policy, least-privilege registry |
| Data lifecycle | Does not confuse images with volumes/DB data and migrations |
| Rollback | Checks previous digest, compatibility, backups, and approval |
| DR | Maintains registry mirrors/retention + config/secret/data restore |
| Evidence | Audited Release ID/digest/config version/tests/approver |
| Practice | Completed lab reusing a local image and simulating registry checks |

## 25. Pre-, During-, and Post-Promotion Checklists

### 25.1. Before Approving a Release Candidate

| Check | Question | Evidence |
|---|---|---|
| Source | Is the source SHA reviewed with no uncontrolled dirty context? | Commit/PR/CI record |
| Dockerfile | Are base image/dependencies/downloads pinned per policy? | Dockerfile + lockfiles |
| Build system | Are trusted builder, platforms, and provenance identified? | Builder identity + CI run |
| Artifact | Was it pushed and its real registry manifest/index digest captured? | `buildx imagetools inspect`, build metadata |
| Immutable identity | Was candidate digest not confused with a local `.Id`? | Release record with `repo@digest` |
| Tests | Were tests run on the exact digest across required platforms? | CI/test artifact references |
| Security | Do scans/SBOM/signatures/provenance verify per policy? | Verified reports and exceptions |
| Registry | Are permissions/immutability/retention sufficient? | Registry ACL, retention review |
| Change | Are Release ID and authorized approver clear? | Approval record |
| Rollback | Is the previous-approved artifact still pullable? | Test/mirror/retention |

### 25.2. Before Deploying to Staging and Production

| Check | Requirement |
|---|---|
| Exact ref | `RELEASE_IMAGE=repository@sha256:<approved-digest>` |
| Correct registry | Environment accesses the right destination repo/digest |
| Platform | Index contains matching runtime platform |
| No rebuild | Deployment stage runs neither `docker build` nor `up --build` |
| Compose/Stack | Inspected effective service image refs and compatibility flags |
| Environment config | Config revision, feature flags, and endpoints reviewed |
| Secrets | Sourced from proper issuer; never leaked in env/logs/manifests |
| Database | Schema compatibility and data migration policy clear |
| Storage | Volume/source belongs to right environment, with backup |
| Security | Non-root, socket access, capabilities, ingress/IAM policy-compliant |
| Release strategy | Canary/rolling/blue-green and stop thresholds selected |
| Operations | Owner, change window, monitoring, and rollback/DR plan ready |

### 25.3. After Deployment

| Check | PASS Criteria |
|---|---|
| Actual image | Running containers/tasks match exact approved digest |
| Version spread | Once rollout completes, no unwanted old tasks remain |
| Health | Startup/readiness and business smoke both pass |
| Data | DB read/write, schema, volumes, message contracts compatible |
| Metrics | Error rate/latency/queue lag/resource usage within SLO |
| Negative tests | No unintended admin/debug routes opened or secrets leaked |
| Audit | Digest, config revision, approver, timestamps, and outcomes logged |
| Recovery | Old digest and database backups remain available |

### 25.4. Warning: Operations Not to Use to Fix Release Drift

The following operations may have roles in other workflows, but **are not ways to guarantee the same image**:

```text
docker build in production on every deploy
docker compose up --build inside a promotion job
docker commit on a running container used as an official release
docker exec apt-get install / npm install to patch a production container
docker tag ...:latest treated as artifact identity proof
docker image prune -a to "synchronize" images across hosts
docker compose down -v to "refresh" the database before release
docker stack deploy with digest-unverified image tags and ignored warnings
docker service update --force to "copy" local volumes between nodes
```

Never perform destructive operations on production just to mask symptoms. Identify **image drift, config drift, runtime drift, or data drift** and fix the right layer.

### 25.5. Short Operator Release Handoff Template

```text
Release ID:       __________________________
Source SHA:       __________________________
Build CI run:     __________________________
Image repo:       __________________________
Index digest:     sha256:___________________
Platforms:        __________________________
Verified SBOM:    __________________________
Verified signer:  __________________________
Staging test:     PASS / FAIL / NOT RUN
Config revision:  __________________________
DB compatibility: __________________________
Prod approver:    __________________________
Rollout strategy: __________________________
Previous digest:  __________________________
Rollback/DR:      __________________________
Runtime evidence: __________________________
Final decision:   GO / HOLD / ROLLBACK / FORWARD FIX
```

**Never store plaintext credentials, production data, or private keys in the handoff form.** It is evidence metadata, not a place for runtime secrets.

## 26. Conclusion

**Promoting the same Docker image across dev, staging, and production is a core principle for preventing release drift.** Matching source commits or tags **do not automatically guarantee** identical artifacts. Building multiple times can pull newer base images/dependencies, use different toolchains or CPU platforms, embed different metadata/feature flags, and yield an image never validated in staging.

Instead, **build once in trusted CI**, push the artifact to a registry, record the **manifest/index digest**, and bind it to the source revision, SBOM, provenance/signatures, scan results, and tests. Upon approval, **promote only the registry artifact by digest** into the next environment. Compose/Swarm deployments must **pull/update the service image reference**, never rebuild in production. When transferring images across registries, verify the **destination digest, platform list, and supply-chain metadata** rather than treating matching tags as sufficient.

Images should contain **immutable code and dependencies**; environment differences such as database endpoints, secrets, flags, volumes, and resource limits belong in **controlled runtime configuration**. The same image digest does not guarantee identical data, security policies, or behavior if config/DB schema/CPU platform differ. Therefore, enforce **artifact-bound** test gates alongside post-deploy readiness, business smoke, data, and security checks.

**Image rollback is not data rollback.** Old image digests can be re-pulled, but database schemas, volumes, transactions, and secrets do not revert automatically. Prepare backward-compatible migrations, previous-approved digests, registry retention/mirrors, backups/PITR, and DR drills. If an older version is no longer safe or data is incompatible, an **approved forward fix** can be wiser than a mechanical rollback.

Summary flow:

```mermaid
flowchart TD
  A["Reviewed source + pinned build inputs"] --> B["Trusted CI: build once"]
  B --> C["Push registry + capture index/manifest digest"]
  C --> D["Verify signature/provenance/SBOM/scan"]
  D --> E["Test exact digest in appropriate environment"]
  E --> F{"Release approved?"}
  F -- "No" --> G["Stop; fix source and release a new candidate"]
  F -- "Yes" --> H["Promote same digest<br/>or verified registry copy"]
  H --> I["Deploy config/secrets/volumes per environment"]
  I --> J["Verify running digest + business/SLO/security"]
  J --> K["Audit + retain artifacts + backup/rollback"]
```

**The final question before hitting Deploy is not just "was the code tested?" but "does the digest about to run match the tested/approved digest, can it run safely with the target config and data, and can we recover if it fails?"**

## References

The official resources below help cross-check features against your actual **Docker Engine, Buildx/BuildKit, Compose, Swarm, OCI image format, and registry versions**. Replace illustrative placeholder digests/repositories with **verified** values before acting on real infrastructure.

- [Docker Docs — Docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): build/push, platforms, metadata files, SBOM/provenance flags, and exporters.
- [Docker Docs — Inspect image manifests with buildx imagetools](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): registry image manifest/index digests and platform lists.
- [Docker Docs — Build multi-platform images](https://docs.docker.com/build/building/multi-platform/): multi-arch image indexes, build methods, and compatibility.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): base images, `ARG`, `ENV`, `COPY`, `USER`, `ENTRYPOINT`, and build steps.
- [Docker Docs — Docker build cache](https://docs.docker.com/build/cache/): layer caching, inputs, and caching behavior.
- [Docker Docs — Docker build secrets](https://docs.docker.com/build/building/secrets/): secrets/SSH mounts in BuildKit instead of credentials in `ARG`/`ENV`.
- [Docker Docs — Image attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM attestations linked to image artifacts.
- [Docker Docs — Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): build origin and trust metadata.
- [Docker Docs — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): component lists/package evidence per image.
- [Docker Docs — Docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): pulling by tag/digest and platform.
- [Docker Docs — Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): local image ID/config, RepoDigests, and platform metadata.
- [Docker Docs — Docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): tags as references, not new release artifacts.
- [Docker Docs — Docker image save](https://docs.docker.com/reference/cli/docker/image/save/): exporting image archives and platform-related caveats.
- [Docker Docs — Docker Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `--env-file`, `.env`, precedence, and variable interpolation.
- [Docker Docs — Environment variables in Compose](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): differences between runtime `environment`, `env_file`, and interpolation.
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): effective configuration and `--images`.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): lifecycle, `--no-build`, and recreate behavior.
- [Docker Docs — Docker Compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/): pulling defined service images.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `image`, `build`, mounts, environment, security settings.
- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): runtime secrets and file-based behavior.
- [Docker Docs — Docker Swarm services](https://docs.docker.com/engine/swarm/services/): service specs, image resolution, task lifecycle.
- [Docker Docs — Docker service update](https://docs.docker.com/reference/cli/docker/service/update/): rolling updates, update monitoring, failure actions, and image changes.
- [Docker Docs — Docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): rolling back service configuration.
- [Docker Docs — Docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): task history/placement and rollout errors.
- [Docker Docs — Docker Stack deploy](https://docs.docker.com/engine/swarm/stack-deploy/): legacy Compose-based Stack semantics and Swarm deployment.
- [Docker Docs — Docker Swarm secrets](https://docs.docker.com/engine/swarm/secrets/): service secret delivery vs. baked image configuration.
- [Docker Docs — Docker volumes](https://docs.docker.com/engine/storage/volumes/): container-writable layers, persistent data, volumes, and backups.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): client/daemon authentication and control-plane access.
- [OCI Image Specification — Image index](https://github.com/opencontainers/image-spec/blob/main/image-index.md): multi-platform index and referenced manifests.
- [OCI Image Specification — Manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md): OCI manifest structure, config/layers, and content-addressability.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): registry manifests/blobs and digest-based APIs.
- [PostgreSQL Documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): backups, logical/physical recovery, and database durability.
- [PostgreSQL Documentation — High Availability and Replication](https://www.postgresql.org/docs/current/high-availability.html): replication/leader decisions belong at the data tier, not image rollout.
