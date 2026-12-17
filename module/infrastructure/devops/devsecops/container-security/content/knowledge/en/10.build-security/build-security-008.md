# Build Reproducibility and Pinned Inputs

> **Chapter:** Build Security  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Container security across the build, distribution, and workload execution lifecycle. This lesson focuses on controlling build inputs, eliminating unexpected image drift, and generating evidence to cross-check artifacts before publishing to a registry. Image scanning, SBOM, registry protection, secrets, Pod/Kubernetes policies, and runtime monitoring work together in subsequent phases.

## Learning Objectives

After this lesson, learners can:

1. Explain *repeatable*, *reproducible*, and *hermetic*, and distinguish **equivalent behavior**, **identical file contents**, and **identical image digest**.
2. Enumerate all inputs affecting Docker/BuildKit build results and pinpoint risks of mutable tags, package versions, Git branches, or URLs.
3. Apply digest/commit pinning, checksummed lockfiles, repository snapshots, fixed platforms/toolchains, and controlled update policies.
4. Identify sources of nondeterminism: timestamps, randomness, file ordering, locales, UID/GID, paths, layer metadata, networking, caching, and CPU architecture.
5. Practice creating a non-reproducible build, replacing it with verifiable inputs, comparing output contents, and building a release checklist.
6. Understand security limits: a reproducible build can still contain malware; digests/lockfiles detect changes yet do not replace source authentication, vulnerability scanning, provenance, and builder isolation.

## 1. Why Is Reproducibility a Security Property?

Suppose the exact same Git commit `f31a...` is built today and tomorrow. Today the image works; tomorrow it pulls in a compromised library because `RUN apk add` or `RUN npm install` fetches a newer version. Nobody modified application code, yet the released artifact changed. Without recording inputs, operations teams struggle to prove *what changed, where it came from, and why it changed*.

**Build reproducibility** is the ability to produce deterministic output from a fully described set of inputs. In DevSecOps, the practical goal is not just "the build runs again successfully," but verifying that the artifact matches the expected outcome of approved source, dependencies, and processes.

Conceptually:

`ARTIFACT = Build(SOURCE, BASE, DEPENDENCIES, TOOLCHAIN, PLATFORM, BUILD_CONFIG, ENVIRONMENT, NONDETERMINISM)`

Whenever any variable can shift unexpectedly, the link between commit and image weakens. Caching can hide a change during one build and expose it on the next.

### 1.1. Three Target Verification Levels to Distinguish

| Verification level | Question | Example | Limits |
| --- | --- | --- | --- |
| **Repeatable** | Can the same pipeline build successfully again and pass tests? | Both runs return HTTP 200 | Outputs may use different dependencies; does not prove identical artifacts |
| **Reproducible output contents** | Do released files share identical checksums? | `sha256sum /app/server` matches across two independent builds | Identical files do not prove identical image metadata/layers |
| **Byte/digest-reproducible image** | Does the normalized OCI artifact share the same digest? | Identical manifest/layer/config digests for same format, platform, and exporter | Requires controlling metadata, timestamps, build tools, and export options |

**Hermetic build** means a build depending solely on declared/controlled inputs, restricting external access (especially networking and undeclared filesystems). Hermeticity is a *supporting control* for reproducibility; it will not make two outputs identical if the tools themselves inject randomness or unnormalized timestamps.

**Deterministic build** means that given the same inputs and relevant environment, the build produces the same output. *Reproducible build* requires being able to repeat that under documented conditions, ideally on an independent runner/builder. Use the three levels in the table as explicit acceptance criteria rather than writing a vague "reproducible."

### 1.2. How Reproducibility Helps Supply-Chain Security

- **Detecting unapproved changes:** two builders receiving identical verified inputs yet producing different artifacts is a signal to investigate.
- **Incident traceability:** pinpoints which base image, package, or tool entered an affected build.
- **Auditability:** from a commit and dependency manifest, another team can run an independent rebuild and compare.
- **Reducing silent updates:** upgrading base images or dependencies becomes an explicit change with review, scanning, and approval.
- **Distribution integrity checks:** digests, signatures, and provenance link artifacts back to approved pipelines and sources.

**Key limit:** if two builders both consume *the exact same pinned malicious dependency*, they can produce the exact same malicious image. Reproducibility verifies consistency—it **does not** by itself prove the code is safe or the supplier trustworthy.

## 2. Diagram of Inputs to Pin

~~~mermaid
flowchart TD
    G["Git commit + submodules<br/>clean source tree"] --> B["Controlled build"]
    D["Dockerfile + build context<br/>ignore/named contexts"] --> B
    I["Digest-pinned base image<br/>registry and platform"] --> B
    P["Package lock + checksums<br/>repo/snapshot"] --> B
    T["Toolchain + BuildKit frontend<br/>versions and config"] --> B
    E["SOURCE_DATE_EPOCH<br/>locale, timezone, UID/GID"] --> B
    X["Network, secrets, cache<br/>permissions and policies"] --> B
    B --> O["OCI image / artifact"]
    O --> H["Digest / SBOM / provenance"]
    H --> R["Registry and release gate"]
~~~

Every arrow is a point where differences can arise or another actor can intervene. For container images, inputs are never just `Dockerfile`. You must simultaneously record the source context, build command, executing builder, and externally fetched inputs.

| Input | Mutable reference | How to pin/record | Security note |
| --- | --- | --- | --- |
| Source code | `main` branch, moving Git tag, dirty working tree | Full commit SHA, clean Git tree; submodule commits; source archive checksum | Review commits and Git origin; hashes do not verify author identity |
| Build context | Running from `.` with temp files, secret files, `COPY . .` | Minimal context, `.dockerignore`, explicit `COPY` lists | Unwanted files can enter layers or alter digests |
| Base image | `FROM alpine:3.21` | `FROM alpine:3.21@sha256:<digest>`; record platform | Digests pin content yet still require source trust/maintenance checks |
| App packages | `npm install` without lock, `pip install foo>=1` | Lockfiles, exact versions, checksums/integrity, lock-enforcing install modes | Package registries are separate trust boundaries |
| OS packages | `apt-get update` against live repo, `apk add` on moving branch | Repository snapshots, managed mirrors, artifact checksums | Pinning name/version alone fails if old packages disappear from repos |
| Toolchain | `latest` compiler, auto-upgrading Buildx/frontend | Digest-pinned toolchain containers; record BuildKit/frontend/compiler versions | Plugins, code generators, and install scripts are executable code |
| Architecture and OS | Builder is AMD64 today, ARM64 tomorrow | `--platform`, kernel/CPU/cross-compile policy as needed | Multi-arch tags can resolve different child images |
| Time/metadata | `date`, mtimes, zip/tar entry order, UID/GID, locale | `SOURCE_DATE_EPOCH`, sorting, fixed timezone/locale, normalized metadata | Causes mismatches even when app logic is unchanged |
| External URL/Git | `curl URL`, `git clone branch` | SHA-256 checksums, commit SHAs, snapshots/vendoring, approved origins | TLS protects transport yet does not lock URL contents |
| Build args, env, secrets | Data from CI or build invoker | Non-sensitive parameter manifest, scoped secret mounts, access control | Never log or put secrets into public manifests or `ARG` |
| Build cache, exporter | Shared cache, overwritable cache ref, differing exporter flags | Trust-separated caches, `--no-cache` for independent checks, record exporter | Cache hits do not prove pinned inputs |

## 3. Pinning Source and Build Context

### 3.1. A Fixed Commit Differs from a Fixed Branch

`git checkout main` depends on the branch state at execution time. `git checkout <full-commit-sha>` determines exact commit contents (apart from external dependencies outside Git). For CI receiving code from Git, record the exact checked-out commit and avoid pulling floating branch data during build steps.

~~~bash
# Run inside the application repository being built.
git rev-parse HEAD
git status --porcelain
git submodule status --recursive

# If fetching external source, use only an approved commit.
git clone https://git.example.org/team/library.git library
git -C library checkout <FULL_APPROVED_COMMIT_SHA>
~~~

`git status --porcelain` should show no modified or untracked files affecting the build in release mode. Notably, sources generated in an earlier pipeline step should be declared as checksummed inputs rather than silently dropped into the context.

**For submodules:** the parent commit references a gitlink, yet the pipeline must actually check out that exact submodule commit; `git submodule update --init --recursive` and checking `git submodule status --recursive` help verify this. Never assume a submodule's default branch represents a fixed input.

### 3.2. Pinning Context Contents Sent to the Builder

Example Python app repo with `src/` and `requirements.lock`, using an allowlist `.dockerignore`:

~~~dockerignore
# Start with an empty context; allow only files used by the Dockerfile.
*
!src/
!src/**
!requirements.lock
~~~

Dockerfile:

~~~dockerfile
COPY requirements.lock /work/requirements.lock
COPY src/ /work/src/
~~~

This keeps `notes.txt`, `.env`, or ad-hoc root files out of the context. Yet **you cannot conclude the entire build is now reproducible**: the Dockerfile can still download over the network, use named contexts, read secret mounts, or generate time-dependent files. If using Dockerfile-specific ignore files, check which ignore file takes precedence for that exact Dockerfile.

Before release, record **source commit**, **context path**, **selected Dockerfile**, **named context list**, **exact build command**, and **non-sensitive parameters**. This forms part of an input manifest—no separate file is needed if the pipeline stores it in a trusted provenance system.

## 4. Pinning Base Images and Package Sources

### 4.1. An Image Tag Is Not a Content Commitment

Two runs of `FROM python:3.13-slim` at different times can pull different images because publishers update the same tag with patches. That is normal maintenance behavior, yet causes release builds to ingest silently shifting inputs.

Comparison:

~~~dockerfile
# Tag reference: convenient, yet content can change.
FROM python:3.13-slim

# Content-pinned syntax for production (replace placeholder with real digest).
# FROM python:3.13-slim@sha256:<APPROVED_FULL_DIGEST>
~~~

Retrieve the digest from the registry for review:

~~~bash
docker buildx imagetools inspect python:3.13-slim
~~~

In the output, inspect the `Digest` of the manifest/index. **Never copy a digest blindly** into docs or take digests from unverified sources. Confirm the registry/repository name, source ownership, image signing policy if used, and approved digest. The `tag@sha256:...` syntax keeps version context human-readable; **the digest** locks the fetched content while the tag is purely descriptive.

**Multi-architecture note:** a digest pointing to a *manifest list/OCI index* can span multiple platform images. Sharing an index digest does not mean `linux/amd64` and `linux/arm64` image bytes are identical. Reproducibility comparisons must fix **the same platform**; record both the index digest and child manifest digest for strict audits.

**Update note:** Pinning a digest too long misses CVE patches. The right workflow uses bots/PRs proposing new digests, scanning & testing, reviewing, and logging upgrade rationale. Reproducibility means **intentional updates**, not freezing dependencies permanently.

### 4.2. Lockfiles Must Pin Both Versions and Contents

| Ecosystem | Practice | Common mistakes |
| --- | --- | --- |
| npm | Commit `package-lock.json`; run `npm ci` in CI | Running `npm install` mutating lockfiles during build; skipping integrity |
| pnpm/Yarn | Commit lockfile; frozen/immutable install mode per tool version | Mismatched package manager versions, or letting builds auto-update locks |
| Python/pip | Pin exact versions with hashes and `pip install --require-hashes`; lock transitive deps too | Writing only `requests>=2`; omitting hashes for transitive dependencies |
| Go | Commit `go.mod` and `go.sum`; record Go version; use trusted module/checksum origins | Thinking `go.sum` captures every environmental condition |
| Maven/Gradle | Pin plugin/dependency versions, use dependency verification and approved repos | Using version ranges, mutable snapshots, unpinned plugins |
| OS packages | Date-stamped repo snapshots/mirrors with checksums, or managed bases holding controlled packages | `apt-get update` then `apt-get install foo` against floating repos |

Minimal Node.js example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/index.js"]
~~~

`npm ci` rejects lockfile/manifest mismatches and refuses to rewrite the lockfile. Still, the Dockerfile above is **not yet enough** for digest-level reproducibility because `node:22-alpine` can shift, the npm CLI comes with the base, lifecycle scripts can execute, and metadata is unnormalized. For release grade, digest-pin the base and fix relevant environment settings.

Python example using hashes *generated and verified by dependency tooling*:

~~~text
# requirements.lock (structural illustration; not a real lockfile to run)
samplelib==1.2.3 \
    --hash=sha256:<CHECKED_HASH_FOR_THE_DISTRIBUTION>
~~~

~~~bash
python -m pip install \
  --require-hashes \
  -r requirements.lock
~~~

**Prerequisite:** Every package installed—including transitive dependencies—must have an exact version and valid hash; multiple hashes may be required for different wheels/sdists. Never fabricate hashes. To restrict networking, prepare a verified wheelhouse/artifact repository ahead of time and run `--no-index --find-links` in the build step.

### 4.3. OS Packages and Network-Fetched Scripts

~~~dockerfile
# NOT fully reproducible if OS repos update between runs.
RUN apt-get update && apt-get install -y --no-install-recommends curl
~~~

Even `curl=7.x.y-z` is insufficient if the repository prunes older versions. Use an immutable repository snapshot/mirror with verified index/metadata signatures, or maintain a managed base image pinned by digest and updated strictly via PRs.

For tarballs or binaries downloaded over HTTPS:

~~~dockerfile
# Checksum verification illustration: substitute real approved URL and SHA.
ARG TOOL_URL=https://downloads.example.org/tool/tool-v1.2.3.tar.gz
ARG TOOL_SHA256=<APPROVED_64_HEX_SHA256>
RUN set -eu; \
    wget -O /tmp/tool.tar.gz "$TOOL_URL"; \
    echo "$TOOL_SHA256  /tmp/tool.tar.gz" | sha256sum -c -; \
    mkdir -p /opt/tool; \
    tar -xzf /tmp/tool.tar.gz -C /opt/tool; \
    rm /tmp/tool.tar.gz
~~~

This is an **illustrative pattern**—do not run until replacing URL and checksum with real values. Checksums detect altered bytes; they are useful only if the expected checksum comes from a trusted process. `curl ... | sh` executes contents before verification, making it unsuitable for this goal.

## 5. Eliminating Nondeterminism from Build Outputs

### 5.1. Sources of Nondeterminism and Controls

| Source | Example causing drift | Normalization/control |
| --- | --- | --- |
| Clocks | `RUN date > build.txt`; compile-time embedded timestamps | Use solely a fixed release timestamp, e.g. `SOURCE_DATE_EPOCH` |
| Randomness | `uuidgen`, `/dev/urandom` in artifact generators | Remove randomness from artifacts; fixed seeds when domain allows |
| File mtime | Checked-out/copied files with varying timestamps | Normalize timestamps during pack/archive/export; never use mtime as data |
| File order | Shell globs, `find`, nondeterministic tar/zip ordering | Sort file lists under fixed locale and archive in canonical order |
| Locale/timezone | Date formatting, collation, encoding | Fix `TZ=UTC` and `LC_ALL=C`/standard locale |
| UID/GID, permissions | Files in layers have differing owners | `COPY --chown=...`, `--chmod`, normalize umask and write modes |
| Paths | Binaries embed `/home/runner-123/...` | Build in standard paths or pass compiler flags to strip/remap paths |
| Toolchain | Auto-updating compilers/plugins | Digest-pin binaries/containers and record config |
| Architecture | `uname -m`, CPU-varying native packages | Specify `--platform` explicitly, use multi-arch-capable toolchains |
| Parallelism | Nondeterministic link/file ordering | Deterministic compiler/linker flags, sorting, and verification |
| OCI config/layers | Created time, archive entry metadata, build info | `SOURCE_DATE_EPOCH`, exporters supporting timestamp/metadata normalization |
| Attestation/provenance | Varying run IDs, timestamps, or paths | Compare the right objects: payload, image manifest, attestations separately |

**`SOURCE_DATE_EPOCH`** is a convention instructing artifact-producing tools to use a fixed timestamp instead of the wall clock. For example, use the approved commit timestamp or a fixed release timestamp. BuildKit supports timestamp normalization features tied to this variable, yet coverage depends on the Dockerfile frontend, exporter, and BuildKit version; **do not assume every timestamp in files and layers vanishes automatically**. Compilers, tar/zip tools, test generators, or custom scripts must actually support or honor fixed timestamps.

An example normalizing metadata right inside a Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG SOURCE_DATE_EPOCH=1735689600
ENV TZ=UTC
WORKDIR /opt/app
COPY --chown=0:0 --chmod=0444 src/message.txt /opt/app/message.txt
RUN printf 'source_date_epoch=%s\n' "$SOURCE_DATE_EPOCH" > /opt/app/build-info.txt
~~~

This example illustrates only controlled **contents** in two output files. The base here still uses a mutable tag; source files and layer metadata may also require extra normalization for identical image digests.

### 5.2. Do Not Confuse a Cache Hit with Reproducibility

BuildKit caches efficiently. If `RUN apt-get update` or `RUN curl ...` already hit cache, a build reuses the old result and looks stable. A fresh runner or `--no-cache` build can pull different packages.

To verify **independently**, run a second build on an ephemeral builder that shares no cache from untrusted domains, with identical inputs and toolchain versions. However, `--no-cache` merely forces steps to re-run; it **does not** lock repositories, networking, clocks, or base images.

When exporting shared caches, never grant untrusted PRs write access to caches consumed by release builds. Governing caches protects build environment integrity, alongside verifying final artifacts.

## 6. Practice A — Creating and Detecting a Non-Reproducible Build

**Objective:** two builds from the same Dockerfile and context produce a differing file due to randomness. This is a safe exercise; no real secrets are needed and nothing is pushed to a registry.

**Prerequisites:** Docker Engine/Desktop, Buildx capable of building Linux containers, a Bash shell (Linux/macOS/WSL/Git Bash), and ability to pull `alpine:3.21`. Run inside a **dedicated lab directory**, never inside a project or workspace holding credentials. The file-creation commands below are learner instructions, not source files of this module.

### Step A1 — Prepare a Minimal Context

~~~bash
mkdir -p reproducible-build-lab/src
cd reproducible-build-lab
printf 'Noi dung co dinh\n' > src/message.txt

cat > .dockerignore <<'EOF'
*
!src/
!src/**
!Dockerfile.*
EOF

cat > Dockerfile.random <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN mkdir -p /artifact && head -c 16 /dev/urandom > /artifact/nonce.bin
COPY src/message.txt /artifact/message.txt
EOF
~~~

Only `src/message.txt` and Dockerfiles are allowed from the context. Yet inside `RUN`, the builder generates random bytes whose source is absent from the pinned input list.

### Step A2 — Build Twice Without Cache

~~~bash
docker buildx build --no-cache --load --progress=plain \
  -f Dockerfile.random -t reproducible:random-a .

docker buildx build --no-cache --load --progress=plain \
  -f Dockerfile.random -t reproducible:random-b .

docker run --rm --entrypoint sha256sum reproducible:random-a \
  /artifact/nonce.bin /artifact/message.txt

docker run --rm --entrypoint sha256sum reproducible:random-b \
  /artifact/nonce.bin /artifact/message.txt
~~~

**Expected:** hashes of `message.txt` match, while hashes of `nonce.bin` differ with overwhelming probability. Despite sharing the same Dockerfile, source, base tag, and local platform, the build is not determined by declared inputs. If `--no-cache` were omitted, cache could preserve the previous nonce and mask the discrepancy.

**Check question:** Was the nonce file inside the context? No. It was created during `RUN`; `.dockerignore` cannot fix nondeterminism generated inside the builder.

## 7. Practice B — Producing Deterministic Outputs and Comparing Them

**Objective:** use identical inputs and a fixed timestamp to create files with matching checksums. This lab checks **output file contents**, without requiring bit-for-bit full-image equality yet.

### Step B1 — Switch to a Dockerfile with Deterministic Data

~~~bash
cat > Dockerfile.fixed <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG SOURCE_DATE_EPOCH
RUN test -n "$SOURCE_DATE_EPOCH" && mkdir -p /artifact && \
    printf 'source_date_epoch=%s\n' "$SOURCE_DATE_EPOCH" > /artifact/build-info.txt
COPY --chown=0:0 --chmod=0444 src/message.txt /artifact/message.txt
EOF

docker buildx build --no-cache --load --progress=plain \
  --build-arg SOURCE_DATE_EPOCH=1735689600 \
  -f Dockerfile.fixed -t reproducible:fixed-a .

docker buildx build --no-cache --load --progress=plain \
  --build-arg SOURCE_DATE_EPOCH=1735689600 \
  -f Dockerfile.fixed -t reproducible:fixed-b .
~~~

`1735689600` is a fixed epoch used as test data; in releases, derive it by convention from an approved commit/source. Avoid `$(date +%s)` since it yields a new value every run.

### Step B2 — Compare by Checksum and Exit Code

~~~bash
docker run --rm --entrypoint sha256sum reproducible:fixed-a \
  /artifact/build-info.txt /artifact/message.txt > fixed-a.sha256

docker run --rm --entrypoint sha256sum reproducible:fixed-b \
  /artifact/build-info.txt /artifact/message.txt > fixed-b.sha256

diff -u fixed-a.sha256 fixed-b.sha256
test "$?" -eq 0 && echo "PASS: NOI_DUNG_TAI_LAP"
~~~

**Expected:** `diff` prints no differences and `PASS: NOI_DUNG_TAI_LAP` appears. If `diff` detects a mismatch, re-check `SOURCE_DATE_EPOCH`, source contents, Dockerfile, platform, and package sources.

Note on the example: `fixed-a.sha256` and `fixed-b.sha256` are created inside the lab directory yet excluded by `.dockerignore`. They do not alter subsequent build contexts.

### Step B3 — Intentionally Break Reproducibility in a Controlled Way

Rebuild the second image with a different epoch:

~~~bash
docker buildx build --no-cache --load \
  --build-arg SOURCE_DATE_EPOCH=1735776000 \
  -f Dockerfile.fixed -t reproducible:fixed-b .

docker run --rm --entrypoint sha256sum reproducible:fixed-b \
  /artifact/build-info.txt /artifact/message.txt > fixed-b.sha256

diff -u fixed-a.sha256 fixed-b.sha256
~~~

**Expected:** `diff` exits non-zero because `build-info.txt`'s hash changed, while `message.txt` stayed unchanged. This confirms time was *made an explicit input* and changes to it are detectable.

### Step B4 — Raising Requirements to Pinning and Image Checks

The lab above left `FROM alpine:3.21` to focus on randomness/time drift. For a real pipeline, complete:

1. Run `docker buildx imagetools inspect alpine:3.21` to inspect and **approve** a specific digest, updating `FROM` to `alpine:3.21@sha256:<APPROVED_DIGEST>`.
2. Record identical Docker/Buildx/BuildKit versions, Dockerfile frontend, and `--platform=linux/amd64` (or the chosen platform); avoid comparing native AMD64 against ARM64.
3. To target **identical image digests**, also control config created time, layer tar metadata, exporter packaging, and annotations/attestations. Check which timestamp normalization features your **actual BuildKit/exporter version supports**; do not extrapolate solely from `/artifact/...` files having identical hashes.
4. Run at least two independent builds with identical inputs without untrusted caches; retrieve OCI manifest digests consistently; if they differ, diff layers/configs/metadata before blaming source.
5. Once normalized and verified, record the approved digest in the release manifest/provenance so deployment pulls by digest rather than mutable tags.

**Why not just compare `docker image inspect --format '{{.Id}}'`?** `.Id` is generally the digest of the **image config in the local image store**, not necessarily the manifest digest pushed to the registry (especially with multi-arch and attestations). Be clear about what is compared and match exporter/platform.

## 8. Building a CI/CD Workflow with Reproducibility Evidence

A sound workflow separates **dependency update paths**, **release build paths**, and **independent verification paths**. Never run unreviewed PR builds on builders holding release secrets or registry push privileges.

~~~mermaid
flowchart LR
  A["PR updating source/lockfile/digest"] --> B["Review + scan + test"]
  B --> C["Approved commit/inputs"]
  C --> D["Release builder A"]
  C --> E["Verifier builder B"]
  D --> F["Artifact + digest + provenance"]
  E --> G["Rebuild + digest/comparison"]
  F --> H{"Meets committed<br/>reproducibility level?"}
  G --> H
  H -->|Yes| I["Sign + push + record"]
  H -->|No| J["Halt release, investigate delta"]
~~~

### 8.1. Input Manifest for a Release

Below is an **illustrative data template**; replace placeholders with real digests/hashes and versions from verified tools. Never copy placeholders as release values.

~~~yaml
release:
  source_commit: "<FULL_APPROVED_COMMIT_SHA>"
  source_dirty: false
  dockerfile: "docker/Release.Dockerfile"
  context: "."
  platform: "linux/amd64"
  base_image: "registry.example.org/team/base@sha256:<APPROVED_DIGEST>"
  lockfiles:
    - path: "package-lock.json"
      sha256: "<LOCKFILE_SHA256>"
  build:
    builder_driver: "docker-container"
    buildkit_version: "<RECORDED_VERSION>"
    dockerfile_frontend: "<RECORDED_REFERENCE_OR_DIGEST>"
    source_date_epoch: 1735689600
  network_policy: "approved-artifact-repositories-only"
  cache_policy: "trusted-release-cache"
  expected_artifacts:
    - "oci-image-manifest"
    - "sbom"
    - "provenance"
~~~

This manifest **contains no** credentials, tokens, passwords, or private keys. For secrets, record only the authorized step identity, scope, and lifetime (never values). If environment or network data can vary, declare it explicitly or design builds not to depend on it.

### 8.2. Pre-Push Verification Gate

A practical verification sequence:

1. **Verify source:** exact commit, clean source tree, pinned submodules/named contexts, and reviewed Dockerfile/workflow edits.
2. **Verify dependencies:** base digest complies with policy; dependency lockfiles remain valid; no unchecked branches/`latest`/mutable URLs.
3. **Verify environment:** matching toolchain, BuildKit/frontend, target platform, non-secret build args, timestamps, and network policy.
4. **Independent build:** build in at least two environments with proper trust boundaries when assurance requires; use safe cache paths and re-check with cache disabled.
5. **Compare at the right level:** at minimum checksums of critical artifacts; if byte-for-byte image equality is required, compare normalized manifest/config/layer digests with clear attestation scope.
6. **Supplemental checks:** CVE scan, secret scan, license/SBOM, and provenance; verify signatures/issuers per organizational policy.
7. **Publish:** push using narrowly scoped credentials, sign final digest, deploy by digest, retain build evidence and rollback procedures.

If a gate fails, never "fix" it by resetting tags or forcing expected digests. Find the root cause of the change and fix inputs/toolchains/configs, or revise committed criteria with evidence.

### 8.3. How Do Provenance, SBOM, and Signatures Relate?

- **SBOM** lists components in a built artifact; helps assess CVE impact and licensing. An SBOM does not prove the build used the right source if generated by an untrusted process.
- **Provenance attestation** describes source, build steps, and executing builder identity per standard schemas. Inspect issuer, contents, signature, and binding to the artifact digest.
- **Image signature** binds a release identity's approval to a digest; signatures verify authenticity/integrity under the defined trust model, not automatically detecting malware.
- **Reproducible builds** add independent verification that an artifact matches declared inputs. Since a compromised builder can emit false provenance statements, independent rebuilds and matching add strong assurance.

In the DEVSECOPS_CONTAINER_SECURITY module, these four pillars form an evidence chain bridging build to registry and deployment. None of them replaces secrets management, container privilege policies, or runtime monitoring.

## 9. Diagnosing When Two Builds Yield Different Results

**Scenario:** Yesterday's release image and today's rebuild have different digests despite identical application commits. Do not jump immediately to assuming an attack; triage layer by layer.

| Symptom | Causes to check | Verification action |
| --- | --- | --- |
| Application file checksums differ | Compiler/plugin/dependency updates, embedded compile timestamps | Compare toolchains, lockfiles, source commits; use binary diff tools |
| Files match yet image config digest differs | Created time, env/labels, user, entrypoint, build args differ | Diff structured `docker image inspect` configs and metadata |
| Config matches, layer digest differs | mtimes, UID/GID, tar entry ordering, file permissions, or extra files | Inspect layer contents and metadata; normalize archives |
| One builder passes, another fails | Differing platform, network, privileges, environment, or package mirror | Record `buildx inspect`, platform, logs, and fetch origins |
| Cached build matches, uncached differs | Mutable fetches or time/network-dependent logic | Check URL/registry digests, repo snapshots, and external `RUN` downloads |
| Project unchanged yet base changed | Tag was updated | Compare old and new image index/manifest digests; pin approved digest |
| Artifact hashes match yet registry manifest differs | Differing exporter, annotations, attestations, or multi-arch index | Compare matching manifest/config/layer objects; inspect attestations separately |
| Lockfile unchanged yet dependencies differ | Install tool ignored lock, registry artifact altered, missing checksums | Enforce strict install modes, check integrity and tool versions |

**Minimal investigation workflow:**

~~~bash
# Record evidence for the current build in managed CI/logging systems.
docker context show
docker buildx ls
docker buildx inspect

# Inspect config and history of a local image if loaded.
docker image inspect reproducible:fixed-a
docker history --no-trunc reproducible:fixed-a
~~~

Never post full logs potentially holding secrets to public places. If tampered packages, mismatched digests, or potential builder compromise are discovered, halt releases, isolate related registry/cache write permissions, and follow incident response procedures. If only build timestamps differ, still fix normalization so verification remains reliable.

## 10. Real-Project Adoption Checklist

| Group | Completion criteria | Evidence |
| --- | --- | --- |
| Source | Explicit commit; no builds from dirty trees; pinned submodules | Commit SHA, checkout state, CI run |
| Context | Send only needed files; no secrets or uncontrolled generated files | `.dockerignore`, Dockerfile, context listing |
| Base | Approved digest; explicit target platform; update policy | Image digest, update PR, and scans |
| Dependencies | Lockfiles/integrity/hashes; trusted repositories/snapshots | Lockfiles and verification results |
| Build tools | Frontend/BuildKit/compiler versions recorded | Builder inspect, toolchain manifest |
| Nondeterminism | Time/randomness/paths/locales/mtimes controlled to target level | `SOURCE_DATE_EPOCH`, build configs, and tests |
| Network | No arbitrary fetches in release; approved endpoints | Network policy, dependency fetch logs |
| Cache | Untrusted PRs cannot write release cache; verifier can build independently | CI cache policy, uncached rebuilds |
| Secrets | Temporary secret mounts/identities; no leaks in ARG/ENV/layers/logs | CI permissions, secret scans |
| Artifacts | Compare matching targets per committed verification level | File checksums, manifest/layer digests, diff reports |
| Release | Signed/published by digest, provenance/SBOM stored, rollback-ready | Registry metadata, signed attestations |

A team can adopt **file-content reproducibility** first, then advance to **image-digest reproducibility** once toolchains and exporters are normalized. Document the committed level clearly; never claim a higher tier simply because a build passed or the main binary's checksum matched.

## 11. Self-Assessment Questions and Scenarios

**Question 1.** Two builds share a commit, yet one runs `npm install` and the other runs `npm ci` with `package-lock.json`. Which reduces dependency drift risk? Does it guarantee identical image digests?

**Question 2.** A Dockerfile uses `FROM debian:bookworm-slim@sha256:...` yet runs `RUN apt-get update && apt-get install -y curl`. What can still cause two builds three months apart to differ?

**Question 3.** Two binaries share identical hashes, yet their registry images have different digests. Name at least three factors to check.

**Question 4.** `docker buildx build --no-cache ...` succeeds on both builders. Does that prove a reproducible build? Why or why not?

**Question 5.** A team pinned their base image digest two years ago and says "our build is reproducible, so we don't need to upgrade the image." Evaluate this view.

**Question 6.** CI builds on x86-64, a verifier builds on ARM64, and both use the exact same OCI index digest. Should image bytes be compared directly? State what additional conditions are needed.

**Question 7.** Unreviewed PRs can edit the Dockerfile, while the release pipeline supplies secrets via BuildKit `--secret`. Are secret mounts safe enough?

### Suggested Answers

1. `npm ci` honors the lockfile and fails on manifest drift; `npm install` can alter dependency state. Neither guarantees matching image digests because bases/toolchains/metadata and lifecycle scripts still affect output.
2. OS repos or package indexes change, and packages get updated/removed; use repository snapshots or bases with locked packages and controlled updates.
3. Check `created` timestamps/config/labels/env; layer mtimes/UID/GID/tar order; platform/manifest lists; exporters and provenance/attestations.
4. No. `--no-cache` does not pin network inputs, randomness, timestamps, or platforms; nor does it perform artifact comparison.
5. Reproducibility and patching are complementary goals. Digests must be updated in a controlled way for vulnerabilities and maintenance policies; pinning forever preserves old vulnerabilities.
6. Must fix identical target platforms, identify the child manifest for the built architecture, and align toolchains/exporters; valid AMD64 and ARM64 images normally differ in bytes.
7. No. `RUN` instructions in the Dockerfile can still read mounted secrets and send them outward; grant credentials strictly to reviewed code/CI paths and sufficiently isolated builders.

## 12. References

- [Reproducible Builds — Documentation](https://reproducible-builds.org/docs/): sources of nondeterminism, timestamps, paths, build environments, and independent verification.
- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): choosing base images, pinning digests, caching, and dependency management.
- [Docker — Build contexts](https://docs.docker.com/build/concepts/context/): local/Git contexts, `.dockerignore`, and named contexts.
- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `COPY --chown/--chmod`, `ARG`, `RUN`, and BuildKit.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance and binding to artifacts.
- [Docker — Cache management](https://docs.docker.com/build/cache/): caching mechanics, cache sources, and usage strategies.
- [SLSA specification](https://slsa.dev/spec/): concepts of source control, builders, and provenance in software supply chains.
- [pip — Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/): using hash-checking mode.
- [npm — npm ci](https://docs.npmjs.com/cli/commands/npm-ci): installing dependencies from lockfiles in automated environments.

**Practical conclusion:** A trustworthy build begins by identifying **exact source, context, base digest, dependencies, toolchain, platform, and parameters**; next eliminating or controlling random variables, re-verifying outputs on an appropriate builder, and retaining evidence bound to the artifact digest. These practices help DevSecOps teams catch unintended changes *before* images are signed, pushed to registries, and run in Kubernetes.
