# Pinning Inputs and Identifying Causes of Non-Reproducible Builds

In the **Image Build, Cache Optimization, and Multi-Stage Build Organization** chapter, this lesson explains how to lock down build inputs and pinpoint why the same source code produces different images across runs. An image may build successfully without being reproducible: a base image may shift under a tag, dependencies may be downloaded at newer versions, build tools may differ, or a build step may depend on timestamps and external state.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images as well as managing networking, storage, resources, security, and the deployment lifecycle. Pinning inputs and tracing causes of non-reproducible builds helps produce trustworthy, inspectable, and consistently deployed images.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish a successful build, a functionally repeatable build, and a content-reproducible build.
- Identify mutable inputs such as base image tags, package repositories, dependencies, toolchains, build contexts, and platforms.
- Pin base images by digest and manage versions of the builder, Dockerfile frontend, and build tools.
- Use lockfiles, checksums, and repository snapshots to fix dependencies.
- Control environment variables, timestamps, locale, network access, and generated data during build steps.
- Distinguish build caching from reproducibility; know when `--no-cache` and `--pull` are useful.
- Collect build metadata and compare images to trace sources of divergence.
- Design a build workflow with declared, verified, and auditable inputs.

## 1. What Does a Reproducible Build Mean?

A build takes inputs and emits an artifact. For container images, inputs typically include source code, the Dockerfile, build context, base images, dependencies, build tools, platform settings, and external data fetched during the build.

There are multiple levels of reproducibility:

| Level | Meaning | Example |
|---|---|---|
| Successful build | A build completes and produces an image | `docker build` exits with code 0 |
| Rebuildable | The process can run again and yield a runnable image | Two builds both yield a working application |
| Functionally equivalent | Images differ in metadata or bytes yet deliver equivalent app behavior | Timestamps differ while binaries behave identically |
| Bit-for-bit reproducible | Identical controlled inputs produce byte-identical artifacts, typically with matching digests | Image configs and layers share identical digests |

The target level depends on the use case. For many systems, functional reproducibility and provenance tracking are the baseline requirement. For supply-chain security, controlled releases, or incident investigation, bit-for-bit reproducibility lets you verify whether an artifact genuinely matches the declared source and toolchain.

A non-reproducible build is not necessarily a Docker bug. The cause usually lies in unpinned inputs or build steps with implicit dependencies. The builder merely executes instructions; if an instruction pulls the latest data from a changing repository, the output can differ even though the Dockerfile stayed the same.

## 2. Viewing the Build Process as a Function with Explicit Inputs

A build can be modeled as:

~~~text
Image output = Build(
  source revision,
  build context,
  Dockerfile,
  base image digests,
  dependency lockfiles,
  package repository state,
  build tools,
  target platform,
  build arguments,
  environment and timestamps,
  external inputs
)
~~~

If any of these inputs changes, the output image can change. Therefore, storing only the Dockerfile and source commit is insufficient to reproduce an image in all cases.

Input groups to control:

1. **Source:** commit, submodules, generated files, file permissions, and working tree status.
2. **Base images:** repository, tag, digest, platform, and image index.
3. **Dependencies:** lockfiles, package versions, checksums, and repository sources.
4. **Toolchain:** compiler, SDK, package manager, Dockerfile frontend, BuildKit, and build utilities.
5. **Build context:** the exact files sent to the builder and `.dockerignore` rules.
6. **Environment:** OS/architecture, environment variables, locale, timezone, timestamps, and proxy settings.
7. **External sources:** binary download URLs, Git repositories, package mirrors, APIs, or data accessed in `RUN`.
8. **Output metadata:** timestamps, labels, image config, compression, and provenance/attestation.

A solid workflow declares critical inputs, pins mutable inputs, and records metadata so others know what produced an image.

## 3. Pinning Base Images by Digest

A common cause of non-reproducible builds is referencing a base image with a mutable tag:

~~~dockerfile
FROM ubuntu:24.04
~~~

The tag `ubuntu:24.04` is a human-readable name, but the registry can update the tag to point to a new digest. When the builder pulls the image at two different times, the same Dockerfile can receive different underlying filesystems.

You can pin a base image by digest:

~~~dockerfile
FROM ubuntu:24.04@sha256:REPLACE_WITH_REAL_DIGEST
~~~

Replace the placeholder with a real digest retrieved from a trusted registry. Combining tag and digest lets readers see the intended version while the digest identifies the exact referenced manifest content.

Inspect image details:

~~~bash
docker buildx imagetools inspect ubuntu:24.04
docker image inspect ubuntu:24.04
~~~

In a multi-stage Dockerfile, pin the base image in every stage:

~~~dockerfile
FROM golang:1.23@sha256:GO_IMAGE_DIGEST AS build
WORKDIR /src
COPY . .
RUN go build -o /out/service ./cmd/service

FROM gcr.io/distroless/static-debian12@sha256:RUNTIME_IMAGE_DIGEST AS runtime
COPY --from=build /out/service /service
ENTRYPOINT ["/service"]
~~~

The digest strings in the example are placeholders, not valid digests to copy directly. Obtain the real digest for the right repository and platform.

If using `COPY --from=nginx:...` or an external source image inside a stage, that source is also an input and must be pinned. Do not pin only the final stage and leave other referenced images unpinned.

### Single-Platform Digests and Image Indexes

A multi-platform tag can point to an OCI image index or Docker manifest list, where each platform has its own manifest. The index digest differs from the `linux/amd64` or `linux/arm64` manifest digest.

When pinning a digest, clarify whether you intend to lock:

- The image index to keep the published set of platforms.
- A specific platform manifest to lock the image for one target architecture.

If the pipeline runs only on `linux/amd64`, specify the platform explicitly during builds and verify the corresponding manifest. If publishing multi-platform images, inspect both the index and each child manifest.

## 4. Pinning Dockerfile Frontend, BuildKit, and Toolchains

A Dockerfile can select its frontend using the syntax directive:

~~~dockerfile
# syntax=docker/dockerfile:1
~~~

This directive selects the Dockerfile frontend version. Frontend tags are also references that can be updated. When strict reproducibility is required, manage frontend and builder versions under an explicit policy instead of letting the build environment pick an unrecorded version.

BuildKit is the builder executing the build graph and caching. BuildKit version, driver, and builder settings can affect features, artifact export behavior, and metadata. Record builder info:

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
docker version
~~~

Beyond Docker/BuildKit, pin the toolchains running inside build images:

- Compilers and linkers.
- JDK, .NET SDK, Go toolchain, Node.js, or Python.
- Package managers and plugins.
- Code generators, minifiers, bundlers, or documentation tools.
- Packaging and compression tools.

Example with Go:

~~~dockerfile
FROM golang:1.23.4@sha256:GO_IMAGE_DIGEST AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/api ./cmd/api
~~~

This example fixes the Go version and uses `go.sum` to verify modules. For stricter reproducibility, pin the toolchain image digest, maintain a trusted module proxy, and control dependencies and build flags.

Avoid floating tags such as `golang:latest`, `node:current`, or `python:3` in release workflows requiring accurate reproducibility.

## 5. Pinning Dependencies with Lockfiles and Checksums

Dependencies are a very common source of drift. If a Dockerfile installs packages by version range or unversioned package names, later builds can pull newer releases.

Unstable examples:

~~~dockerfile
RUN npm install
RUN pip install requests
RUN apt-get update && apt-get install -y curl
~~~

These commands do not fully specify dependency versions. Results can vary by time, registry state, and transitive dependencies.

### Node.js: Use Lockfiles and npm ci

Keep `package-lock.json` in source control and use:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci
~~~

`npm ci` installs from the lockfile and fits automated builds. Fix Node.js and npm versions in the toolchain; lockfile changes should be reviewed alongside package changes.

### Python: Pin Versions and Verify Hashes

A requirements file can declare exact versions:

~~~text
requests==2.32.3
urllib3==2.2.3
~~~

To verify package contents, generate a lockfile with hashes and install using:

~~~bash
pip install --require-hashes -r requirements.lock
~~~

Version pinning alone may be insufficient if a package source permits replacing artifacts under the same name/version or if transitive dependencies are unlocked. Hashes confirm downloaded packages match approved artifacts.

### Java/Maven: Avoid Dynamic Versions

Prefer fixed versions and controlled dependency management. Avoid version ranges and `SNAPSHOT` dependencies in release builds when stable outputs are needed. Maintain a wrapper and versioned plugin configurations:

~~~bash
./mvnw -B -ntp verify
~~~

The Maven Wrapper selects a consistent Maven version, though you still need to pin JDK, plugins, dependencies, and repositories. With Gradle, use the Gradle Wrapper and dependency locking/verification where appropriate.

### Operating System: Package Repositories Can Change

Example:

~~~dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Putting `apt-get update` and `apt-get install` in the same instruction prevents stale cached package lists. However, this **does not guarantee bit-for-bit reproducibility**: the package repository can update package versions and transitive dependencies.

To fix OS package inputs, use a timestamped repository snapshot or an immutable internal mirror, pin package versions, and record repository metadata. Check transitive package versions, not only direct packages.

## 6. Controlling Binaries or Source Downloaded from the Internet

Downloading a binary directly from a URL can yield different content on a later build if the file at that URL is replaced:

~~~dockerfile
RUN curl -fsSL https://example.com/tool/latest/tool.tar.gz -o /tmp/tool.tar.gz
~~~

A `latest` URL does not identify fixed content. Instead, use an explicit version and verify its checksum:

~~~dockerfile
ARG TOOL_VERSION=2.4.1
ARG TOOL_SHA256=REPLACE_WITH_APPROVED_SHA256

RUN curl -fsSLo /tmp/tool.tar.gz \
      "https://example.com/tool/$TOOL_VERSION/tool-linux-amd64.tar.gz" \
    && echo "$TOOL_SHA256  /tmp/tool.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/tool.tar.gz -C /usr/local/bin \
    && rm /tmp/tool.tar.gz
~~~

Checksums must come from a trusted source or verified release metadata. If fetching from Git, pin a full commit SHA rather than a branch like `main` or a mutable tag. For Git submodules, record each submodule's commit.

When tools support digital signatures, verify signatures and publisher identity in addition to checksums. A checksum proves a downloaded file matches the provided hash; it does not by itself prove the hash came from a trusted publisher.

## 7. Pinning Build Context and Source Revision

With the same Dockerfile, a different build context can yield a different image. A build context may contain:

- Uncommitted source code.
- Files generated by an earlier step.
- Local configuration files.
- Files with differing executable bits or metadata.
- Git submodules on different commits.
- Files added or excluded by `.dockerignore`.

In CI, check out an explicit commit and build from a clean working tree. Record the commit SHA:

~~~bash
git rev-parse HEAD
git status --short
git submodule status
~~~

If `git status --short` shows uncommitted changes, determine whether those files enter the build context. A build on a developer laptop with locally generated files can differ from a CI build even on the same commit.

`.dockerignore` is also part of the build inputs. Editing this file changes which files are included in or excluded from the context, affecting caching and output. Do not use overly broad ignore rules without checking.

Trace context inputs using the commit SHA, submodule status, hashes of generated files, and build metadata. When tight control is needed, construct the context from a source archive or clean checkout via a standardized process.

## 8. Fixing Platform and Execution Environment

Images can vary by OS and CPU architecture. Building on `linux/amd64` versus `linux/arm64` can produce different binaries, packages, or layers. If no platform is specified, the builder may default to the host environment's platform.

Specify the platform explicitly:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag example/api:repro-test \
  --load \
  .
~~~

For multi-platform:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.2.0 \
  --push \
  .
~~~

Record:

- Target platform.
- Builder platform.
- Whether QEMU/emulation or a native builder is used.
- Compiler and toolchain versions for each platform.
- Whether dependencies include native binaries.

Building via QEMU can differ from native builds due to execution environment and toolchain differences. For exact comparisons, run on builders matching the platform or document the emulation setup clearly.

Beyond architecture, environment variables such as `LANG`, `LC_ALL`, `TZ`, `umask`, and timezone settings can affect sort ordering, encoding, date/time formatting, or generated files. Set explicit values rather than relying on host defaults.

Example:

~~~dockerfile
ENV LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    TZ=UTC
~~~

Ensure the image includes matching timezone data if the application depends on a timezone database. Setting `TZ` alone does not install or update timezone data.

## 9. Controlling Timestamps and Time-Dependent Generated Data

A subtle cause of non-reproducibility is build output containing the timestamp of when the build ran. Example:

~~~dockerfile
RUN date -u > /app/build-time.txt
~~~

Every build writes different content, altering the layer and image. Packaging tools can also embed file modification times, archive timestamps, or generated metadata during the build.

Some tools support `SOURCE_DATE_EPOCH` to normalize timestamps. You can use the commit timestamp:

~~~bash
export SOURCE_DATE_EPOCH="$(git log -1 --format=%ct)"
docker buildx build \
  --build-arg SOURCE_DATE_EPOCH="$SOURCE_DATE_EPOCH" \
  --tag example/api:repro-test \
  --load \
  .
~~~

The Dockerfile must declare `ARG` if build steps read this variable:

~~~dockerfile
ARG SOURCE_DATE_EPOCH
~~~

BuildKit can apply `SOURCE_DATE_EPOCH` to certain metadata and processes; tools inside the image that create binaries, archives, or packages must also honor the variable or have their own timestamp normalization flags. Passing the variable without tools that consume it will not automatically make every file deterministic.

Avoid embedding real-time timestamps inside the image unless required. If you need to record build timestamps for traceability, consider placing them in provenance/attestation or separate release metadata, because changing timestamps can alter image digests.

## 10. Build Arguments, Environment, and Secrets Can Alter Outputs

`ARG` and `ENV` play different roles:

- `ARG` supplies values during the build.
- `ENV` sets environment variables inside the image, which can be inherited when containers run.

If a build depends on `ARG`, record the values passed. Example:

~~~dockerfile
ARG APP_VERSION
RUN ./build.sh --version "$APP_VERSION"
~~~

If a pipeline passes different `APP_VERSION` values, outputs can differ even when source is unchanged. Build arguments that select dependencies or features must be saved in build metadata.

Never use `ARG` or `ENV` to pass secrets. Secrets can persist in layers, build history, or metadata. With BuildKit, use secret mounts:

~~~dockerfile
# syntax=docker/dockerfile:1.7
RUN --mount=type=secret,id=package_token \
    ./download-private-dependencies.sh
~~~

Build command:

~~~bash
docker buildx build \
  --secret id=package_token,src=./package-token.txt \
  --tag example/api:1.0 \
  .
~~~

Secret mounts avoid placing secrets directly into layers normally, though scripts can still accidentally write secrets to files or logs. If downloaded dependencies vary depending on permissions or secret state, build outputs can still vary. Pin dependencies and record secret versions or access policies, never logging secret values.

## 11. Distinguishing Build Cache from Reproducibility

Build caching is a speed optimization. The builder can skip an instruction if it determines relevant inputs have not changed and a valid cache entry exists.

Caching is not a source of truth for reproducibility:

- A cache hit does not prove external inputs are pinned.
- A cache miss does not guarantee the output will match the previous run.
- Assigning a new tag does not force the builder to rerun instructions.
- `--no-cache` does not make package repositories or external URLs immutable.
- `--pull` can update the base image when using a mutable tag, changing the output.

Two frequently confused options:

~~~bash
# Bypass build cache
docker build --no-cache -t example/api:check .

# Check/pull base image per pull policy
docker build --pull -t example/api:check .

# Combine both when diagnosing
docker build --pull --no-cache -t example/api:check .
~~~

If the base image is pinned by digest, `--pull` can fetch content matching that digest without shifting the digest to new content. If the base image uses a mutable tag, `--pull` can fetch a newer release.

When diagnosing, test builds both with and without cache, but do not draw conclusions from one run alone. Inspect which inputs and layers changed. Caching can hide a step's reliance on unpinned external data, yet clearing cache does not fix that root cause.

## 12. Sources of Non-Reproducible Builds

The table below summarizes common causes and controls:

| Source of Variation | Symptom | How to Control |
|---|---|---|
| Base image uses a mutable tag | Builds at different times get different base filesystems | Pin digests for every stage |
| Package repository changes | Same install command receives different versions | Snapshot repositories, pin versions and transitive dependencies |
| Dependencies lack lockfiles | Versions or dependency trees shift | Lockfiles, checksum/hash verification |
| Unpinned binary download URL | Downloaded file changes over time | Explicit version, checksum, and signature verification |
| Mutable Git branch or tag | External source changes while Dockerfile is unchanged | Pin full commit SHA |
| Unclean build context | Developer machine and CI have different files | Clean checkout, check `git status`, control generated files |
| Unpinned toolchain | Compiler or package manager produces different output | Pin toolchain images and wrappers |
| Different platforms | Binaries or packages vary by architecture | Specify `--platform`, builder, and emulation explicitly |
| Timestamps or random data | Image changes after every build | Normalize timestamps, seeds, and file generation order |
| Default locale/timezone | Generated contents vary by host | Set `LANG`, `LC_ALL`, `TZ` explicitly |
| Hidden env vars or build args | Local build differs from CI | Declare and record all values affecting output |
| Network/API calls in `RUN` | Output depends on external service state | Vendoring, snapshots, checksums, or disable network in build steps |
| Dockerfile frontend/BuildKit changed | Cache, metadata, or outputs differ | Record and manage builder/frontend versions |
| Metadata/provenance/compression | Manifest or digest differs despite similar filesystem | Compare config/layer digests and standardize output policy |

## 13. Diagnostic Workflow When Two Builds Produce Different Results

When the same source revision produces images with different digests, investigate systematically from inputs to outputs:

### Step 1: Verify Source and Build Context

~~~bash
git rev-parse HEAD
git status --short
git submodule status
~~~

Compare commits, submodules, generated files, and `.dockerignore`. If contexts differ, resolve those differences before comparing builders.

### Step 2: Inspect the Dockerfile and Base Images

Locate every `FROM`, `COPY --from`, `ADD` using URLs/Git, and `RUN` commands fetching data. Identify which tags are mutable, which digests are pinned, and which platform is selected.

### Step 3: Check Dependencies

Verify whether lockfiles are committed, package versions are exact, repositories are snapshotted, and dependency installers are pinned. Check transitive dependencies, not only direct packages.

### Step 4: Inspect Builder and Environment

~~~bash
docker version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

Compare BuildKit, driver, platform, OS/architecture, build arguments, environment, locale, and timezone across both environments.

### Step 5: Compare Builds With and Without Cache

~~~bash
docker buildx build --no-cache --platform linux/amd64 --load -t example/api:rebuild-a .
~~~

Rerun with identical inputs and a different temporary tag. If results vary, inspect steps with timestamps, network downloads, or dynamic data. Do not treat a different tag as proof of different content; compare image IDs, configs, and layer digests.

### Step 6: Pinpoint What Differs

Inspect image details:

~~~bash
docker image inspect \
  --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}} CREATED={{.Created}}' \
  example/api:rebuild-a
~~~

Docker's Image ID is the digest of the image configuration, not the registry manifest digest. To inspect the pushed manifest and digest:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:rebuild-a
~~~

If image config digests differ, compare config metadata, history, timestamps, environment, labels, and entrypoint. If configs match while manifest digests differ, inspect manifest annotations, compression, media types, provenance, or export flags. When a layer digest differs, locate that layer and examine the files or command that produced it.

### Step 7: Eliminate Implicit Dependencies

Replace mutable URLs with versions and checksums, pin base images, add lockfiles, normalize timestamps, fix platforms, and make every output-affecting parameter a recorded input. Then rebuild in a clean environment.

## 14. Example Dockerfile with Explicitly Pinned Inputs

The following illustrates a Go Dockerfile. Replace digests with real verified values:

~~~dockerfile
# syntax=docker/dockerfile:1.7

FROM golang:1.23.4@sha256:GO_BUILDER_DIGEST AS build
WORKDIR /src

ENV CGO_ENABLED=0 \
    GOOS=linux

COPY go.mod go.sum ./
RUN go mod download

COPY . .
ARG SOURCE_DATE_EPOCH
RUN go build \
    -trimpath \
    -ldflags="-buildid=" \
    -o /out/api \
    ./cmd/api

FROM gcr.io/distroless/static-debian12@sha256:RUNTIME_IMAGE_DIGEST AS runtime
COPY --from=build /out/api /api
USER 65532:65532
ENTRYPOINT ["/api"]
~~~

Controls in this example:

- Base images for both `build` and `runtime` stages are pinned by digest.
- The Go version is explicit in both tag and digest.
- `go.mod` and `go.sum` lock modules.
- Build context is controlled by source revision and `.dockerignore`.
- The binary is built with `-trimpath` to reduce build machine paths in the output.
- The `runtime` stage holds only the runnable binary, without the compiler.

`SOURCE_DATE_EPOCH` is declared so normalized timestamps can be passed if build steps or tools consume it. This example does not by itself guarantee bit-for-bit output across all scenarios; you must still verify toolchains, module proxies, builder, real digests, platform, and metadata.

## 15. Recording Build Provenance and Metadata

To investigate an image later, store metadata alongside each build:

| Metadata | Values to Record |
|---|---|
| Source revision | Commit SHA and submodule commits |
| Build context | Context source, checkout status, and generated file hashes |
| Dockerfile | File path and contents/version |
| Base images | Repository, platform, and digest per stage |
| Dependencies | Lockfile hashes and repository snapshots |
| Toolchain | Docker CLI, BuildKit, frontend, compiler, and package manager |
| Build parameters | Non-sensitive build args, target, and platform |
| Output | Repository, tag, image/config digest, and manifest digest |
| Timestamps | Build time and `SOURCE_DATE_EPOCH` if used |
| Provenance | Pipeline-generated attestation or metadata, if any |

BuildKit can generate provenance attestations depending on version and configuration. Attestations document the origin and build process of an artifact; they do not by themselves make a build deterministic. Check builder and registry policies to see how attestations are exported, stored, or attached to images.

Never record secrets in provenance, build logs, or labels. Store only safe identifiers, versions, or references needed for traceability.

## 16. Designing More Hermetic Builds

A hermetic build uses only declared and controlled inputs rather than silently accessing external state. Hermeticity can be increased incrementally:

1. Pin base images and toolchains.
2. Use lockfiles and verify dependency hashes.
3. Use package mirrors or repository snapshots.
4. Control source, submodules, and generated files.
5. Pass build args and environment explicitly.
6. Normalize timestamps, locale, timezone, and random seeds where tools support it.
7. Restrict network access in steps that do not need to download data.
8. Store provenance and artifact digests.

BuildKit supports restricting network access for an instruction:

~~~dockerfile
RUN --network=none ./build-from-vendored-dependencies.sh
~~~

This works when all dependencies have already been downloaded or vendored. If a build step still needs a package repository or API call, disabling network access will fail the build; in that case, separate a versioned, checksum-verified fetch step and build offline from the fixed data.

Hermetic builds reduce environmental coupling, though they do not automatically guarantee safety or correctness. Verify input integrity, publisher provenance, access controls, and artifact quality.

## 17. Pre-Release Image Checklist

- [ ] Source revision and submodules are clearly identified.
- [ ] Working tree is clean; generated files and build context are controlled.
- [ ] Every base image across all stages is pinned by digest.
- [ ] Dockerfile frontend, BuildKit, and toolchain versions are recorded.
- [ ] Dependency lockfiles are committed and used in the build.
- [ ] Package repositories or mirrors have controlled state.
- [ ] Externally downloaded binaries are verified with checksums/signatures.
- [ ] Platform, architecture, and emulation mode are specified.
- [ ] Build args and environment affecting output are declared.
- [ ] Timestamps, locale, and timezone are normalized when needed.
- [ ] Secrets are never written into images, layers, or logs.
- [ ] Build cache is treated as an optimization, not a guarantee of reproducibility.
- [ ] Image config, layer digests, and registry manifest digest are recorded.
- [ ] Smoke tests and artifact checks are complete.
- [ ] Provenance or build metadata is stored with the release record.

## Common Misconceptions

### Using a version tag means the base image is pinned

Tags can be updated. To lock base image content, use a digest and specify the matching platform.

### Having a lockfile guarantees a reproducible build

Lockfiles lock only part of the dependencies. You must still control the package manager, toolchain, repository, base image, source, platform, and timestamps.

### --no-cache makes builds reproducible

`--no-cache` only tells the builder not to reuse cache for build steps. It does not lock URLs, package repositories, base image tags, or dynamic data.

### --pull always makes builds more reliable

`--pull` checks/pulls base images per pull policy. With mutable tags, it can cause inputs to change; with pinned digests, content stays defined.

### Two images with the same tag have identical content

Tags are mutable references. Compare digests or content metadata, not just tag names.

### Two differing manifest digests mean the application binary must differ

Manifests can differ due to metadata, compression, annotations, or provenance while binaries are identical. Compare config digests, layer digests, and contents at the appropriate level.

### Offline builds automatically mean secure

Disabling network access reduces external dependencies during a build step, yet previously downloaded inputs still require source, checksum, and access verification.

## Self-Check

1. Why can `FROM ubuntu:24.04` produce different images at two points in time even if the Dockerfile did not change?
2. How does a digest differ from a tag, and which stages in a multi-stage Dockerfile need pinned digests?
3. What two layers of control do lockfiles and checksums add for dependencies?
4. Why does running `apt-get update && apt-get install` in a single `RUN` still not guarantee bit-for-bit reproducible builds?
5. How do `--pull` and `--no-cache` differ?
6. What sources in the build context can cause a developer machine and CI to produce different images?
7. What does `SOURCE_DATE_EPOCH` assist with, and why is passing this variable alone not enough?
8. If two builds have different manifest digests yet identical layer digests, which metadata should be checked?
9. Design a more hermetic build workflow for an application using a package manager and an externally downloaded binary.
10. What metadata should be saved to trace a published image back to its source revision and toolchain?

Once you can pin base images, dependencies, toolchains, build contexts, platforms, and external data sources, you can reduce variation across builds and systematically diagnose why an output image is not reproducible.
