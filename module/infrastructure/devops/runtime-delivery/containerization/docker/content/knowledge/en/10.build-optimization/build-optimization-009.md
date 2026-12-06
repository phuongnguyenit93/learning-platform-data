# Pinning Inputs and Identifying Factors That Make Builds Non-Reproducible

## 1. Why Can the Same Dockerfile Still Produce Different Images?

A Dockerfile describes the steps to build an image, yet **a Dockerfile is not the entire input set of a build**. The outcome also depends on the base image, source files and metadata in the build context, downloaded packages, compiler/runtime, host OS and architecture, build commands, environment variables, build timing, external data, and Docker builder configuration.

For example, a team builds an API image with:

```dockerfile
FROM python:3.13-slim
RUN pip install requests
COPY . /app
CMD ["python", "/app/app.py"]
```

Two builds a month apart can pull **two different base images** from the `python:3.13-slim` tag, install **two different dependency versions** because `requests` is unpinned, or copy **different generated files** from the context. One successful build does not prove the next build will yield an identical artifact.

**Input pinning** means recording and locking the content identity or version of every component the builder consumes, instead of letting floating references drift over time. This is foundational for incident investigation, rollbacks, catching environment drift, and securing the software supply chain.

```mermaid
flowchart TD
    S["Source code and build context"] --> B["Docker Build / BuildKit"]
    I["Base image: tag or digest"] --> B
    D["Dependencies: lockfiles, checksums, registry"] --> B
    T["Toolchain + platform + build args"] --> B
    X["Network / clock / env / external sources"] --> B
    B --> O["Image: layers + config + manifest"]
    O --> R["Verify contents, metadata, provenance"]
```

In a DevOps system, the goal is not merely "fast builds." **A solid build must be fast enough, reliable, traceable in origin, and reproducible when needed.** BuildKit caching cuts compute cost, yet caching never locks external sources or replaces output verification.

## 2. Distinguishing Re-Runnable, Functionally Reproducible, and Byte-Reproducible

The word "reproducible" is easily misunderstood. Before optimizing, align on criteria:

| Level | Verification question | Example | Limitation |
|---|---|---|---|
| **Re-runnable build** | Does running the same workflow produce a working image? | Rerunning `docker build .` starts the server. | Image may still differ in dependencies or contents. |
| **Functionally reproducible** | Does the app deliver identical features, APIs, and expected behavior? | Two images pass the same test suite with equivalent responses. | May differ in bytes, metadata, or package versions. |
| **Content reproducible** | Do key files/binaries inside the image have identical contents? | Binary hashes and dependency lists match. | Image ID/digest may still differ due to timestamps or metadata. |
| **Bit-for-bit reproducible** | Given controlled inputs and environment, does the final artifact have the exact same bytes/digest? | Two image configs, manifests, and layers match by defined criteria. | Requires handling clocks, file ordering, packaging tools, metadata, and attestations. |

With Docker, you must also clarify **what is being compared**:

- Local **Image ID** is normally the digest of the image configuration object; changing config metadata changes the ID.
- **Filesystem diff IDs** represent uncompressed layers; matching diff IDs do not automatically guarantee identical registry manifests.
- **Manifest digests** and **image index digests** in a registry represent distributed objects; one tag can point to a multi-platform index.
- **Runtime behavior** can still differ even with identical image digests if containers receive different environment variables, secrets, networks, volumes, or resource limits.

Never treat "two `docker run` invocations printed identical output" as proof that images are bit-for-bit identical; conversely, two images with different digests do not automatically behave differently. Test criteria must fit release, audit, and rollback requirements.

## 3. Mapping Inputs That Need Pinning

| Input source | Unstable example | How to control | What still requires attention |
|---|---|---|---|
| **Base image** | `FROM node:latest`, `FROM python:3.13-slim` | Pin image by verified digest and lock platform | Digest locks content identity, not future vulnerabilities or registry availability. |
| **Source code** | Building from a dirty working tree with uncommitted edits | Record commit SHA, verify Git status, validate context | Untracked files can still sneak into the build context. |
| **App dependencies** | `pip install requests`, unlocked `npm install` | Lockfiles, exact versions, checksums, deterministic install modes | Registries/packages can vanish; native modules depend on platform. |
| **OS packages** | `apt-get update && apt-get upgrade -y` | Fixed repo snapshots/mirrors, explicit versions, pinned base image | Repositories can change or drop old package versions. |
| **Git/HTTP artifacts** | `git clone main`, `curl URL` | Pin commit SHA and/or content checksum; mirror artifacts in a trusted store | HTTP URLs are not content identities. |
| **Compiler/toolchain** | `go:latest`, installing default compiler from distro repo | Pin runtime, compiler, plugins, and build frontend | Compilers can still embed timestamps or paths into binaries. |
| **Architecture** | Building without platform flags across amd64/arm64 hosts | `--platform linux/amd64` or explicit target | Cross-builds may require QEMU and compatible toolchains. |
| **Time and metadata** | `date`, packaging timestamps | Standardized epoch, fixed timestamps, supporting tools | Not every tool honors `SOURCE_DATE_EPOCH`. |
| **Build arguments** | `--build-arg VERSION=latest` | Record explicit values in manifests/CI; govern provenance | `ARG`/`ENV` are unsuitable for secrets. |
| **Builder** | Differing Docker Desktop, BuildKit, or frontend versions | Record builder/frontend versions and export settings | Attestations, compression, and export metadata can differ. |
| **Network and external services** | Build calling an API returning "latest" data | Digest-addressed artifacts, mirrors/snapshots, restricted network | Local cache can mask dynamic inputs during workstation tests. |

You cannot "pin everything" with one Dockerfile line. You need an **input contract** covering source commit, Dockerfile and build context, base digest + platform, lockfiles, download sources, toolchain, build args, builder version, and export settings.

## 4. Pinning Base Images by Digest Instead of Relying Only on Tags

A Docker tag is a **reassignable name**. `python:3.13-slim` signals the intended version stream, yet registry maintainers can publish patched images under that same tag. Pulling later can resolve the tag to new content.

A `sha256` digest references a **registry object by content**, so the same digest identifies the same object as long as the registry retains it. Common syntax:

```dockerfile
# REPLACE_WITH_VERIFIED_DIGEST is a placeholder; not a runnable Dockerfile as-is.
FROM python:3.13-slim@sha256:REPLACE_WITH_VERIFIED_DIGEST
```

**Never invent or copy an unverified digest.** Retrieve digests from a trusted registry/manifest recorded by your release workflow. One way to inspect:

```bash
docker buildx imagetools inspect python:3.13-slim
docker pull --platform linux/amd64 python:3.13-slim
docker image inspect python:3.13-slim \
  --format 'ID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

`docker buildx imagetools inspect` displays the registry manifest/index and platform entries. `docker image inspect` reports local image metadata; `RepoDigests` may be empty for locally built images.

### 4.1. Pinning the Platform Too

A tag can point to a **multi-platform image index**. The index digest fixes the index object, yet the builder must still choose a manifest matching `linux/amd64`, `linux/arm64`, or another target.

```bash
docker build --platform linux/amd64 -t demo/api:amd64 .
docker build --platform linux/arm64 -t demo/api:arm64 .
```

The two builds can differ completely because binaries and packages target different architectures. For reproducible comparisons, fix **the same platform** alongside the index digest—or select the platform-specific manifest digest directly.

Digest pinning **does not mean stopping updates**. When security patches arrive, operators evaluate a new digest, run tests, and roll out in a controlled manner. Pinning enables predictability and rollback; it does not replace upgrading.

### 4.2. Watch Out for Multi-Stage Images

```dockerfile
FROM golang:1.23 AS build
RUN go version

FROM alpine:3.20
COPY --from=build /out/server /usr/local/bin/server
```

In production Dockerfiles, pin **both the build stage and runtime stage base images**. Pinning only the final stage is insufficient: the compiler, linker, and dependencies in the build stage directly shape the final binary. The snippet above illustrates two `FROM`s; it is incomplete without steps producing `/out/server`.

## 5. Pinning Dependencies and Downloads Inside `RUN`

Even with a pinned base image, builds diverge when `RUN` reaches out over the network.

### 5.1. Application Dependencies

Unpinned example:

```dockerfile
RUN pip install flask
```

The package manager can pick a newer version or different transitive dependency depending on when it runs. Control this with lockfiles and integrity checks suited to each ecosystem:

| Ecosystem | Approach | Notes |
|---|---|---|
| Python/pip | Version-pinned `requirements.txt`; `pip install --require-hashes -r requirements.txt` with full hashes | Hash mode requires locking and providing hashes for all installed requirements, including transitive dependencies. |
| Node.js/npm | Commit `package-lock.json`; use `npm ci` | Fix Node/npm versions, OS/architecture, and audit `postinstall` scripts that fetch extra artifacts. |
| Java/Maven/Gradle | Lock dependency versions/catalogs, metadata/artifact checksums, and verification | Avoid dynamic versions like `+` or `LATEST`; control plugins and repositories. |
| Go | Commit `go.mod` and `go.sum`; pin Go toolchain, module proxy, and VCS sources | `go.sum` verifies module contents yet cannot make binaries identical across differing compilers/envs. |
| Rust/Cargo | Commit `Cargo.lock` for applications; fix toolchain and target | Build scripts, native libs, and build features can still depend on the environment. |

Example pinned and hashed Python requirements (syntax illustration; replace values with verified hashes):

```text
example-package==1.2.3 \
    --hash=sha256:REPLACE_WITH_VERIFIED_PACKAGE_HASH
```

```dockerfile
COPY requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir --require-hashes \
    -r /app/requirements.txt
```

**This is an illustration, not a ready-to-install package.** In real projects, generate lockfiles with ecosystem tooling, audit all dependencies and hashes, and commit them to version control. Ensure packages remain available via a trusted source or mirror; pinning versions alone does not guarantee upstream retention forever.

### 5.2. Operating System Packages

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

Putting `apt-get update` and `apt-get install` in the same `RUN` avoids stale layer indexes, yet **does not make package versions immutable**. Upstream repositories can publish newer versions or retire older ones.

If strict reproducibility is required, use snapshot repositories/mirrors with fixed retention policies and specify approved package versions. Writing `apt-get install package=version` against a moving repository can cause **builds to fail** once that version disappears upstream.

Similarly, `apk add` or `dnf install` can shift as repository metadata changes. Pick pinning controls aligned with your distro, mirror security, and patching policy.

### 5.3. Git, URLs, and Scripts Downloaded from the Internet

Hard-to-reproduce patterns:

```dockerfile
# Patterns NOT recommended for builds requiring reproducibility.
RUN git clone --depth 1 https://example.invalid/project.git /src
RUN curl -fsSL https://example.invalid/install.sh | sh
```

`git clone` pulls the default branch HEAD; `curl | sh` fetches potentially mutable scripts and executes them without verification. Instead:

1. Pin **commit SHAs** for Git sources rather than branch names. Verify commit signatures/provenance per supply-chain requirements.
2. For HTTP artifacts, record the content digest and verify its **checksum** before unpacking or executing. URLs and version numbers in filenames are not proof of content identity.
3. If using BuildKit/Dockerfile frontend features such as `ADD --checksum` for HTTP URLs, supply a real verified checksum and enforce source policies.
4. Prefer placing trusted artifacts into an internal registry/artifact store with retention policies rather than relying on external endpoints that may change or disappear.

If a download genuinely must pull dynamic data, treat that output as **a new versioned input** and record its resulting digest rather than claiming the image is reproducible from the old Dockerfile alone.

## 6. Source Code and Build Context Are Inputs Too

A Dockerfile using `COPY . .` can pick up uncommitted files: `.env`, test outputs, IDE temp files, logs, or stale build folders. These can alter image contents or cause cache misses.

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY . .
CMD ["python", "app.py"]
```

A more predictable workflow:

- Record the **commit SHA** or source archive digest; verify working tree cleanliness at build time.
- Define the **build context** and `.dockerignore` explicitly; never rely on `.gitignore` as Docker's filter.
- Scope `COPY` narrowly: transfer only needed files, e.g., `COPY app.py /app/app.py`.
- For generated sources/assets, define explicit generation steps, inputs, and tools; never rely on "accidental" pre-generated files on a developer laptop.
- When multiple environment-specific Dockerfiles exist, check Dockerfile-specific ignore files and how Compose/CI set context.

```dockerignore
.git
.venv
**/__pycache__
**/*.pyc
*.log
.env
**/.env
dist
build
```

**Never place real secrets in the context assuming `.dockerignore` makes it safe.** Ignore files trim inputs sent to the builder, without replacing secret management; secrets committed into an earlier image layer do not vanish when you add an ignore rule later.

### 6.1. A Git Commit Does Not Replace a Full Input Manifest

`git rev-parse HEAD` tells you the active commit, yet:

- The working tree may contain uncommitted modifications.
- Build commands may consume generated files outside Git.
- Submodules or external VCS sources may sit at different states.
- Build scripts may fetch packages, plugins, or artifacts over the network.

A commit SHA is **one vital input**, not a complete build record. When debugging, capture the actual Dockerfile, build args, lockfiles, context, artifact sources, and platform.

## 7. Time, Randomness, Ordering, and Metadata as Nondeterminism Sources

Even after pinning base images and dependencies, **output bytes** can differ due to build-environment factors:

| Factor | Example | Possible effect | How to reduce variance |
|---|---|---|---|
| Clock | `RUN date > /app/build-time.txt` | File changes on every build | Omit unneeded timestamps or use a fixed epoch |
| Randomness | `RUN head -c 16 /dev/urandom > id.bin` | Output bytes differ | Never bake random IDs/secrets into images; generate at runtime if needed |
| File ordering | Building archives from `find` or map iteration | File and archive order varies | Sort inputs and standardize packaging |
| File mtime/owner/mode | `COPY` from different hosts; `tar` tools | Layer/archive metadata differs | Normalize metadata as supported by toolchain |
| Timezone/locale | Commands formatting dates/times or sorting text | Results vary by `TZ`/locale | Fix consistent configuration, e.g., UTC and fixed locale |
| Build paths | Compilers embedding source paths in binaries | Binaries differ despite identical source | Set flags to trim paths / normalize debug symbols |
| Build concurrency | Non-deterministic archivers/build scripts | Outputs vary by scheduling | Enable deterministic modes and sort inputs |
| Image config | Created timestamps, labels, annotations | Image ID/digest differs despite identical filesystem | Normalize metadata and epochs if supported by tools |
| Packaging/compression tools | Compression levels, exporters, metadata | Registry blob/manifest digests differ | Fix builder/exporter settings and compare at the right artifact layer |

`SOURCE_DATE_EPOCH` is a common convention for passing a **fixed timestamp** to tools supporting reproducible builds. BuildKit and several toolchains integrate with it, though setting the variable alone **does not guarantee every compiler, asset pipeline, or script honors it**.

Example of an intentionally non-reproducible command:

```dockerfile
RUN date -u +%Y-%m-%dT%H:%M:%SZ > /app/build-time.txt
```

With identical Dockerfile and source, each execution of this step writes a different timestamp. If a build hits the cache, the old timestamp stays, making two builds on the same machine appear identical **because of caching rather than determinism of the `RUN` step**.

Avoid embedding changing build timestamps into the filesystem or OCI labels when targeting bit-for-bit reproducibility, unless you treat that timestamp as a **recorded fixed input**.

## 8. Practice: Pinning a Base Image and Comparing Two Builds

This lab uses **Python's standard library**, installing zero PyPI packages so we can isolate base image and context effects cleanly. Requires Docker Engine, Docker CLI, and pull access for the Python image. Use no secrets in lab files.

### 8.1. Project Structure

Create `pinning-demo`:

```text
pinning-demo/
├── Dockerfile
├── .dockerignore
├── app.py
└── message.txt
```

Contents of `message.txt`:

```text
Hello from a pinned-input Docker build
```

Contents of `app.py`:

```python
from pathlib import Path

message = Path("/app/message.txt").read_text(encoding="utf-8").strip()
print(message)
```

Contents of `.dockerignore`:

```dockerignore
.git
.venv
**/__pycache__
**/*.pyc
.env
**/.env
*.log
```

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
# Default uses a tag so the example runs immediately; CI should override with an approved digest.
ARG BASE_IMAGE=python:3.13-slim
FROM ${BASE_IMAGE}

WORKDIR /app
COPY --chown=10001:10001 app.py message.txt /app/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 10001:10001
CMD ["python", "/app/app.py"]
```

`ARG BASE_IMAGE` precedes `FROM` so the builder can select the base image. `COPY` transfers only the two needed files rather than the whole directory. `USER` lowers runtime privileges; it is not a dependency-pinning control.

### 8.2. Build Baseline to Verify the Project

From `pinning-demo`:

```bash
docker build --progress=plain -t demo/pinning:baseline .
docker run --rm demo/pinning:baseline
docker image inspect demo/pinning:baseline \
  --format 'ID={{.Id}} RootFS={{json .RootFS.Layers}}'
```

Expected stdout:

```text
Hello from a pinned-input Docker build
```

**This baseline does not yet pin the base digest**; the `python:3.13-slim` tag can point to new contents in future builds. This step simply verifies that the Dockerfile and program work.

### 8.3. Retrieve a Digest and Build with a Fixed Platform

Inspect the manifest/index:

```bash
docker buildx imagetools inspect python:3.13-slim
```

Pick a **verified real digest** aligned with your release workflow and record the base reference. If choosing an image index digest, pass `--platform` to lock the selected variant. If choosing a platform-specific manifest digest, confirm it matches the target architecture.

The command below is a **template requiring placeholder substitution**, not to be run verbatim:

```bash
docker build --progress=plain --platform linux/amd64 \
  --build-arg BASE_IMAGE=python:3.13-slim@sha256:REPLACE_WITH_VERIFIED_DIGEST \
  -t demo/pinning:pinned .
```

With a valid digest, the builder pulls the specified base image by content rather than resolving the latest tag target. If the chosen image lacks the requested platform or the registry no longer serves the object, the build errors out; pinning **prioritizes determinism**, without guaranteeing infinite upstream availability.

### 8.4. Compare Two Independent Builds

Once the digest reference is set, run two builds (replace the placeholder in each command):

```bash
docker build --no-cache --progress=plain --platform linux/amd64 \
  --build-arg BASE_IMAGE=python:3.13-slim@sha256:REPLACE_WITH_VERIFIED_DIGEST \
  -t demo/pinning:run-a .

docker build --no-cache --progress=plain --platform linux/amd64 \
  --build-arg BASE_IMAGE=python:3.13-slim@sha256:REPLACE_WITH_VERIFIED_DIGEST \
  -t demo/pinning:run-b .

docker image inspect demo/pinning:run-a \
  --format 'ImageID={{.Id}} RootFS={{json .RootFS.Layers}}'
docker image inspect demo/pinning:run-b \
  --format 'ImageID={{.Id}} RootFS={{json .RootFS.Layers}}'

docker run --rm demo/pinning:run-a
docker run --rm demo/pinning:run-b
```

When comparing:

1. Identical output from both `docker run` commands proves only **matching functional behavior for that check**.
2. Matching `ImageID` and `RootFS.Layers` provides stronger evidence of content/config reproducibility under the tested conditions.
3. If IDs differ, check build args, base digest, platform, context files, timestamps, toolchain, and metadata before assuming functional drift.
4. `--no-cache` avoids reusing step results from cache, yet **does not lock network calls or dynamic sources**. Test on a different builder or clean environment when strict evidence is required.

To assert reproducibility at the registry level, you must also control export mode, manifest/index generation, layer compression, and metadata/attestations, and compare **the exact digest of the distributed artifact type**. Never infer a registry digest solely from `docker image inspect`.

## 9. BuildKit Caching Speeds Builds Up Without Locking External Content

BuildKit caches steps according to inputs and the build DAG. Results can be reused when source, Dockerfile instructions, and related inputs stay unchanged.

Example:

```dockerfile
COPY requirements.txt /app/requirements.txt
RUN pip install -r /app/requirements.txt
COPY app.py /app/app.py
```

Placing dependencies ahead of source keeps `app.py` edits from reinstalling packages. Yet if `requirements.txt` does not pin full versions, a **cache hit** can hide newer dependency releases on the registry, while a subsequent clean build pulls different packages.

| Observation | What NOT to conclude | How to check |
|---|---|---|
| `RUN` step shows `CACHED` | "Remote package sources haven't changed" | Inspect lockfiles/hashes, repository sources, and test a clean build |
| `docker build --no-cache` yields a different image | "Cache broke the image" | Check dynamic inputs, timestamps, randomness, and toolchains |
| Machine A builds fast, Machine B builds slowly | "Images A and B must differ" | Distinguish execution cost from resulting bytes |
| Cache mount holds fresh files | "Cache contents definitely enter final image" | Inspect final filesystem layers; cache mounts have a separate lifecycle |
| Two history entries share `CREATED BY` | "Layers are definitely byte-identical" | Compare RootFS diff IDs and actual artifacts |

**Caching is a performance optimization, not an input-pinning policy.** In particular, `RUN curl ...`, `RUN git clone ...`, and `RUN apt-get update ...` can yield varying outputs over time even when the Dockerfile is unchanged.

### 9.1. Cache Mounts, Secret Mounts, and Networking

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip --version
```

Cache mounts speed up package downloads/compilation, yet mount data **is not automatically a filesystem layer in the final image**. It can still affect performance and occasionally command behavior if tools skip integrity verification.

For builds needing secrets, use BuildKit `RUN --mount=type=secret` or SSH mounts as appropriate. **Never pass secrets in `ARG`/`ENV` or copy them into layers.** Supplying a secret via mount does not make remote content reproducible; if the secret grants access to a mutable repository, that repository must still be pinned.

When all required artifacts are internal and network access is unneeded, building in a network-restricted environment helps catch hidden external dependencies. Enable offline/network-restricted modes only when the Dockerfile and builder support them; many steps require prior registry access to fetch base images or packages.

## 10. Multi-Stage, Multi-Platform, and Output Artifacts

A multi-stage Dockerfile keeps compilers out of the final image:

```dockerfile
FROM golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/server .

FROM alpine:3.20
COPY --from=build /out/server /usr/local/bin/server
USER 10001:10001
CMD ["/usr/local/bin/server"]
```

This is an illustrative skeleton, not standalone without Go source. For reproducibility, pin **both stages' base images**, Go modules and toolchain, package sources, platform, and build settings. `-trimpath` reduces file-path leakage in binaries without eliminating all nondeterminism.

For multi-architecture builds:

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  -t example.invalid/team/server:1 .
```

This is a syntax illustration, not a push command. Distributing multi-platform images requires supportive builders, exporters, and registries; local storage, manifests, and provenance vary by setup. Test every platform, select index or manifest digests per policy, and record toolchain details.

Changes in export config, annotations, provenance/attestations, or timestamps can alter the **registry artifact digest** even when the application binary is identical. Verification should separately compare **binaries**, **filesystem layers**, **image config**, and **manifests/indexes**.

## 11. Recording an Input Manifest for CI/CD and Traceability

A pipeline can store a build manifest so anyone can answer "where did this image come from?" Illustrative structure (populate fields from actual build runs):

```yaml
build:
  source_commit: "REPLACE_WITH_COMMIT_SHA"
  source_clean: true
  dockerfile: "Dockerfile"
  context: "."
  platform: "linux/amd64"
  base_image: "python:3.13-slim@sha256:REPLACE_WITH_VERIFIED_DIGEST"
  dependency_lock: "requirements.txt"
  builder_version: "REPLACE_WITH_BUILDX_AND_BUILDKIT_VERSION"
  source_date_epoch: "REPLACE_WITH_FIXED_EPOCH_IF_USED"
  artifact_digest: "sha256:REPLACE_WITH_RESULT_DIGEST"
```

This is **not a mandatory standard schema**; you can use CI metadata, SBOMs, build provenance / SLSA attestations, or signing/verification systems. Values must reflect reality:

- `source_clean: true` is valid only after checking the actual working tree and context.
- `dependency_lock` must have versioned/verified contents, not just a filename.
- `artifact_digest` must come from the actual exported artifact, never inferred from a tag.
- Build arguments, secondary Git sources, HTTP downloads, secret IDs, and source registries should also record **appropriate identifiers**, never secret values.

A clean release flow:

1. Select a reviewed source commit/tag and lock the build context.
2. Resolve the base digest from an approved list and fix the target platform.
3. Verify lockfiles, hashes, and artifact/mirror availability.
4. Run the build with a recorded toolchain/builder; avoid injecting unneeded variance into layers.
5. Run tests, scan the image, generate SBOM/provenance, and sign when policy requires.
6. Record the published artifact digest and promote that exact digest across environments rather than rebuilding from floating tags.
7. Review security updates periodically: pinning must be paired with a controlled digest-rotation workflow.

**Never confuse "same tag" with "same image"**: `myapp:prod` can move, whereas `myapp@sha256:...` identifies exact registry content. Safe rollbacks require recording the deployed digest/version and data migrations to restore—not just a tag name.

## 12. Hard-to-Reproduce Scenarios and How to Investigate

| Symptom | Suspect source of variance | How to check |
|---|---|---|
| Same Dockerfile pulls different base today | Base tag moved to a new digest | Check `docker buildx imagetools inspect`, base digest, and pull policy |
| Clean build gets different dependencies than cached build | Unpinned packages or changed registry | Check lockfiles/hashes, build logs, package index, and mirrors |
| Images built on amd64 and arm64 have different IDs | Differing platforms/toolchains | Record `--platform`, manifest/index digest, and target CPU |
| Binary differs despite identical source commit | Compiler flags, timestamps, paths, or non-Git dependencies | Compare toolchain, `SOURCE_DATE_EPOCH`, binary hashes, build args |
| CI build differs from developer workstation | Differing build context, ignore files, env, or builder | Compare `-f`, context directory, lockfiles, platform, builder |
| Image grows or shifts due to stray files | `COPY . .` captured logs/caches/generated data | Audit `.dockerignore`, input files, and history |
| Rebuilding with `--no-cache` yields new data | `RUN` fetches dynamic URLs, clocks, or randomness | Inspect network fetches, file-generation inputs, and timestamps |
| `apt-get install package=version` suddenly fails | Version was removed from the live repository | Use snapshots/mirrors with retention; verify sources |
| Identical history yet different image digest | History does not capture all layer/config/export bytes | Compare RootFS diff IDs, config, and manifest |
| Identical local image ID yet different registry digest | Differing export, compression, manifest, or attestations | Inspect registry artifact and exporter settings |
| Pinning digest breaks pulls | Registry dropped object, lacks permissions, or platform mismatch | Check access, retention, and target manifest |
| Two containers behave differently despite same image | Differing runtime env, secrets, volumes, network, or external services | Compare runtime configuration, not only the Dockerfile |

### 12.1. Useful Observation Commands

```bash
# Inspect tag/digest and available variants in the registry.
docker buildx imagetools inspect python:3.13-slim

# Inspect build context/metadata and local layer list.
docker history --no-trunc demo/pinning:baseline
docker image inspect demo/pinning:baseline \
  --format 'ImageID={{.Id}} Created={{.Created}} RootFS={{json .RootFS.Layers}}'

# Inspect builder version and build progress (if tools are available).
docker buildx version
docker buildx ls
docker build --progress=plain -t demo/pinning:baseline .
```

Read `docker history` to spot `RUN`/`COPY` steps and dynamic build clues; use `docker image inspect` for config and layer digests; read build logs to observe cache hits. All three complement each other—**no single command proves full supply-chain security or reproducibility**.

## 13. Self-Check Exercises

1. Why is `FROM python:3.13-slim` insufficient to lock base image contents? How does a digest reference differ from a tag?
2. If a base image is a multi-platform manifest index, why must you also fix `--platform`?
3. Why might pinning `requests==X.Y.Z` still fail to reproduce an entire Python environment if transitive dependencies and wheels are uncontrolled?
4. Does `apt-get update && apt-get install package=version` guarantee that version remains available forever in the repository? What condition must the package source meet?
5. Why can `COPY . .` cause two builds from the same Git commit to diverge?
6. When does `SOURCE_DATE_EPOCH` help, and why is setting this variable alone insufficient?
7. If two `docker run` invocations print the same string, what level of reproducibility does that prove? Does it prove identical image digests?
8. Why is BuildKit reporting `CACHED` not proof that remote package/URL sources remained unchanged?
9. Must every base image in a multi-stage build be controlled? Why is pinning only the final stage insufficient?
10. Under what circumstances can two builds share an identical local image ID yet produce different registry artifact digests?
11. If a pipeline produces functionally identical images that differ byte-for-byte, which layers of information would you compare to find the cause?
12. How can you use fixed digests for reliable rollbacks while avoiding holding onto a vulnerable base image for too long?

### Answer Key

- **Questions 1–2:** Tags can move; digests bind content. A multi-platform index still needs a concrete platform variant selected.
- **Questions 3–4:** Transitive dependencies, hashes, and toolchains must be locked; OS repositories need snapshots/retention to preserve older packages.
- **Questions 5–6:** Contexts can hold local/generated files and metadata; epochs help only when pipeline tools honor them.
- **Questions 7–8:** Identical functional output does not prove identical bytes; caching reuses past results without locking dynamic sources.
- **Questions 9–10:** Build stages shape the final artifact; config, compression, manifests/indexes, and attestations affect published digests.
- **Questions 11–12:** Compare source, binaries, layers, image config, manifests, and builder metadata; rotate digests proactively after security checks.

Input pinning transforms a Docker build from "a script tied to the current environment" into a workflow that can be **explained, verified, and repeated under defined conditions**. Combining base digests, lockfiles, build context control, toolchains, platforms, timestamps, and provenance reduces build drift, surfaces unexpected changes early, and puts Docker image deployments and rollbacks on solid footing.
