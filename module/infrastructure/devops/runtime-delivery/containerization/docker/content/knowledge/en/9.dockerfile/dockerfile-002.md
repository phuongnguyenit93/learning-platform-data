# FROM and Choosing the Right Base Image

## 1. Lesson Objectives

In a Dockerfile, the `FROM` instruction is the starting point for packaging an application into a Docker image. Choosing a base image directly affects **application compatibility**, **distribution size**, **build speed**, **patchability**, **attack surface**, and **how incidents are troubleshot while the container is running**.

A tiny image is not always the best choice. For example, a Python application using native libraries may install easily on Debian slim but run into compatibility issues or require extra compilation on Alpine. Conversely, a statically compiled Go application may not need a full Linux distribution toolset in the final runtime image.

This lesson belongs to the **Dockerfile** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module. It connects `FROM` to Docker Engine architecture, images and containers, BuildKit, multi-stage builds, resource management, build optimization, and supply chain security.

After completing this lesson, you will be able to:

- Explain the syntax, role, and scope of the `FROM` instruction in a Dockerfile.
- Distinguish **repository**, **tag**, **digest**, **CPU/OS platform**, and **image manifest/index**.
- Compare Debian/Ubuntu, Alpine, distroless/chiseled, `scratch`, and language-specific runtime images.
- Select a base image based on runtime, native dependencies, CA certificates, debuggability, trust, update cadence, and image size.
- Use multi-stage builds to separate **build** and **runtime** environments.
- Inspect images and perform updates, version/digest pinning, and vulnerability scanning using appropriate workflows.

## 2. What does `FROM` do in a Dockerfile?

`FROM` declares the **base image or preceding stage** from which a build stage begins. It provides the base filesystem and metadata on which subsequent instructions such as `WORKDIR`, `RUN`, `COPY`, `USER`, and `CMD` build a new image.

Example:

```dockerfile
FROM python:3.13-slim-bookworm
WORKDIR /app
COPY app.py .
CMD ["python", "app.py"]
```

Line-by-line meaning:

1. `FROM` selects a Python image based on Debian Bookworm slim. It provides Python and runtime components already present in the image.
2. `WORKDIR` sets the working directory inside the image/container.
3. `COPY` brings `app.py` from the build context into the new image.
4. `CMD` declares the default command when creating a container.

**`FROM` does not run a container.** It instructs the builder on the foundation for creating an **image**. Only when using `docker run`/Compose or an equivalent deployment tool does Docker Engine create and start a container from the built image.

### 2.1 General syntax

```dockerfile
FROM [--platform=<platform>] <image> [AS <stage-name>]
```

In the syntax above:

- `<image>` is an image reference, such as `alpine:3.21`, `python:3.13-slim-bookworm`, or `registry.example.com/team/base:1.4`.
- `--platform` is an optional flag selecting a specific platform, such as `linux/amd64` or `linux/arm64`.
- `AS <stage-name>` names the stage, allowing later instructions to reference it, such as `COPY --from=build ...`.

A Dockerfile must contain `FROM` to define a stage (aside from declarations before `FROM` permitted by the Dockerfile frontend, such as global `ARG` and certain directives). Each new `FROM` starts a new **build stage**. Not every stage appears in the final image.

### 2.2 `FROM` does not always point to a registry

Example using an earlier stage as the base:

```dockerfile
FROM alpine:3.21 AS base
RUN mkdir -p /opt/example

FROM base AS test
RUN echo "Stage test" > /opt/example/result.txt
```

Here, `FROM base` references the **stage named `base` in the same Dockerfile**, without requiring a registry image named `base`.

`FROM scratch` is a special case: `scratch` represents an empty starting filesystem, not a minimal Linux image with a shell. It is typically useful for programs packaged so they do not depend on external libraries/runtimes.

## 3. Image reference: name, tag, and digest

### 3.1 Repository and tag

Example:

```text
docker.io/library/python:3.13-slim-bookworm
|______________________| |_________________|
        repository              tag
```

- **Repository** identifies where image versions are managed.
- **Tag** is a human-readable reference name such as `3.13-slim-bookworm` or `1.4.2`.
- If no registry is explicitly given, Docker typically uses a default registry per name-resolution rules.
- If no tag/digest is specified, Docker typically defaults to the `latest` tag; **`latest` does not guarantee the newest version or latest security patches**.

A tag **can be updated to point to different image content**. The same Dockerfile using `FROM python:3.13-slim-bookworm` at two different times may build on two different filesystem versions if upstream updated the tag and the builder pulled the image again.

Explicitly specifying a tag expresses compatibility intent, but does not guarantee identical bytes over time.

### 3.2 Digest: pinning referenced content

An image reference can use a digest in the form:

```dockerfile
# Syntax example; replace placeholder with an actual verified digest.
FROM python:3.13-slim-bookworm@sha256:<actual-digest>
```

This example line **cannot be built directly** because `<actual-digest>` is just a placeholder. An actual digest is a valid SHA-256 string provided by the registry.

Comparison:

| Reference | Pros | Limitations |
| --- | --- | --- |
| `python:3.13-slim-bookworm` | Readable, expresses runtime line and distro | Tag can change; later builds may use new content |
| `python@sha256:<digest>` | Locks content to the specified digest | Less readable; must be proactively updated for patches |
| `python:3.13-slim-bookworm@sha256:<digest>` | States version intent while pinning content | Must track digests and update intentionally when needed |

**A digest pins content; it does not prove that content is secure.** A digest-pinned image can still contain critical vulnerabilities, come from an untrusted publisher, or be end-of-life.

### 3.3 Manifest, image index, and multi-architecture

Common tags often point to an **image index/manifest list**, listing images for multiple platforms such as `linux/amd64` and `linux/arm64`. When pulling/building, Docker selects the variant matching the requested platform and available capabilities.

The digest of an **index** differs from the digest of a **manifest for a single specific platform**. When pinning digests, know whether the digest locks a multi-architecture index or a single-platform manifest, especially in pipelines running across multiple CPU types.

Do not guess that an image supports ARM64 just because its tag name matches an AMD64 image; check the metadata and verify manifests exist for the target deployment platform.

## 4. Criteria for choosing the right base image

No single base image is optimal for every application. Evaluate **correct execution** first, followed by optimization and security.

| Criterion | Question to answer | Practical impact |
| --- | --- | --- |
| Runtime and version | Which Python/Node/Java/.NET/Go version does the app need? | Must match language runtime, ABI, and framework |
| Native dependencies | Are there C/C++ libraries, extensions, fonts, media codecs, or external binaries? | Affects glibc/musl choice, package manager, and dependency installation |
| OS/platform | Do you need `linux/amd64`, `linux/arm64`, or Windows? | Image must have matching manifests; binaries must match CPU/OS |
| Support/patching schedule | Are the base distro and runtime still maintained? | End-of-life images are hard to patch and increase operational risk |
| Distribution source | Are the registry, publisher, and release pipeline trustworthy? | Reduces risk of spoofed images, typosquatting, and supply chain attacks |
| Default privileges | Does the image run as root or non-root? Does it need special capabilities? | Determines privilege level of container processes |
| Size | How many nodes pull the image, how often, and at what registry cost? | Impacts distribution speed and storage footprint |
| Debugging and operations | Are a shell, package tools, CAs, timezones, or DNS tools needed? | Overly stripped images can be harder to troubleshoot during incidents |
| Compliance and org standards | Are SBOMs, signatures, licenses, or internal sources required? | Must satisfy software governance workflows and evidence requirements |
| Reproducibility | Must CI and production builds match? | Consider digest pinning and dependency version control |

**Prioritize in context:** small images are advantageous, but never trade application correctness, patchability, or incident response capability just to save a few megabytes.

### 4.1 Distinguishing small size from attack surface

Reducing tools and packages **can** reduce exploitable components, but you cannot deduce "smaller images are always safer." A small image can still contain an outdated runtime or compromised dependency.

Security must evaluate **actual full contents**, publisher trust, runtime privileges, container configuration, update cadence, and scanning/verification controls.

## 5. Common base image categories

### 5.1 Language images on Debian/Ubuntu

Illustrative example:

```dockerfile
FROM python:3.13-slim-bookworm
```

Images in this group typically offer a rich package ecosystem and runtimes that readily support libraries built for Linux with **glibc**, making them a good fit for many Python, Node.js, or Java applications with native modules.

Pros:

- Widely used software and development documentation.
- Broad compatibility with native libraries and prebuilt wheels/packages.
- Required OS packages can be installed in a **build stage** using distro tools.

Trade-offs:

- May contain more components than a minimal runtime image.
- Still requires updating both the base image and application dependencies.
- `slim` variants may lack packages/tools found in full development images.

Do not assume Debian slim is always larger than Alpine by a fixed amount; size depends on versions, runtimes, and actual files in each image.

### 5.2 Alpine Linux

Example:

```dockerfile
FROM alpine:3.21
```

Alpine typically has a small base footprint, uses **musl libc**, and uses the `apk` package manager. It is a solid choice for applications and binaries prepared appropriately.

**Checks before using Alpine:**

- Are native dependencies compatible with musl, or only built for glibc?
- Do Python wheels and Node native addons have versions suited to Alpine?
- If packages must be compiled from source, are build time and added layer sizes still better than Debian slim?
- Are required diagnostic tools and CA certificates/timezone data included or do they need to be added?

Many "works on Debian but fails on Alpine" errors are libc/native binary issues, not Dockerfile `FROM` bugs.

### 5.3 Distroless and chiseled runtimes

**Distroless** or **chiseled** images focus on containing only essential runtime components, typically omitting shells, package managers, and many development tools.

Reference example for a statically compiled Go application:

```dockerfile
FROM gcr.io/distroless/static-debian12:nonroot
```

Pros: limits unnecessary tools in the final runtime environment and can support non-root policies. Trade-offs: harder to run `docker exec ... sh` or install diagnostic packages live during an incident. You must prepare logging, metrics, healthchecks, and external debugging strategies.

Not all distroless images are identical in libc, CA store, timezone, CPU architecture, or default user. For example, `static` fits self-contained binaries; dynamically linked apps must use a runtime base providing those shared libraries.

### 5.4 `scratch`: an empty filesystem

`scratch` is for applications that can run without a shell, dynamic linker, or external runtime libraries in the image:

```dockerfile
FROM scratch
COPY --from=build /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

This is an illustrative **runtime stage** snippet that only works when the `build` stage has produced a compatible `/out/server` binary. If the binary is dynamically linked and lacks an interpreter/shared libraries, the container will fail to start even though the file exists.

A `scratch` image does not inherently include `/bin/sh`, `curl`, `ls`, a CA store, a timezone database, or `/etc/passwd`. If the application needs TLS root certificates or timezone data, supply them appropriately or choose a different base. Specifying `USER` with numeric UID/GID avoids relying on user names that do not exist in an empty filesystem.

`scratch` is not the best default for every service; it fits best once dependencies and observability needs are clearly understood.

### 5.5 Windows base images

Windows container applications require a Windows base image and an appropriate platform/host configuration. Standard Linux images cannot run applications dependent on Windows APIs. Base images such as Server Core or Nano Server offer different API sets and compatibility levels; host/container OS versions and isolation modes must be evaluated.

Shell, `apt`, `apk`, and Linux PID namespace examples in this lesson do not apply verbatim to Windows containers.

### 5.6 Build images and runtime images do not have to match

A stage with compilers, package managers, test tools, and debug symbols is only needed at **build time**. The runtime stage can omit those tools if the compiled binary or packaged app runs independently.

This is why multi-stage builds typically **shrink runtime size** and reduce unnecessary components shipped to production, without forcing the build stage to lack tools.

## 6. Selection patterns by workload

| Application type | Commonly considered base | Mandatory checks |
| --- | --- | --- |
| Python web using wheels/native extensions | Python image on Debian slim | Python version, ABI/glibc, apt dependencies, CAs, non-root |
| Pure Python, few dependencies | Python slim; Alpine if dependencies are compatible | Package install speed and wheel availability on musl |
| Node.js with native addons | Node image matching distro/ABI | glibc/musl, Node version, build toolchain, user |
| Java JVM | Maintained JRE/runtime image, chiseled/distroless if compatible | JVM version, TLS, fonts, locale, memory ergonomics |
| Statically compiled Go | Distroless static or `scratch` | CGO, CAs, timezone, DNS, CPU architecture |
| Dynamically linked Go/C/C++ | Distro/runtime image with compatible libraries | Dynamic loader, glibc/musl, `ldd` in build/debug stage |
| CLI/batch utility needing a shell | Alpine/Debian slim depending on binary | Shell, coreutils, permissions, lifecycle, schedule |
| Windows service | Supported Windows base | Host OS compatibility, Windows APIs, and isolation |

Tag names in this table are **reference categories**. In real deployments, verify image digests, version support status, and test results on the target architecture.

## 7. Multi-stage builds: separating build tools from the runtime environment

A Dockerfile with multiple `FROM` instructions creates multiple stages. The builder can use a different base image for each stage, then copy only required artifacts into the runtime stage.

```mermaid
flowchart LR
  SRC["Source code + go.mod/go.sum"] --> B["Build stage: golang image + toolchain"]
  B --> BIN["Binary /out/server"]
  BIN --> R["Runtime stage: distroless static"]
  R --> IMG["Release image"]
  IMG --> C["Container on Docker Engine"]
```

### 7.1 Go example: full builder, minimal runtime

Example Dockerfile assuming the project has `go.mod`, `go.sum`, and package `main` at `./cmd/server`:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: use toolchain on the build machine's architecture.
FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
WORKDIR /src

# BuildKit provides TARGETOS/TARGETARCH automatically; declare ARG to use in stage.
ARG TARGETOS
ARG TARGETARCH

COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download

COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

# Stage 2: runtime image without compiler or module cache.
FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=build /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Key points:

1. `FROM --platform=$BUILDPLATFORM` selects the toolchain image matching the **builder's** architecture to avoid emulating the compiler when cross-compiling with Go.
2. BuildKit supplies `TARGETOS` and `TARGETARCH` for the output platform; `ARG` declarations inside the stage make them available to `RUN`.
3. `CGO_ENABLED=0` produces a Go binary independent of the C runtime when source code and dependencies support it. If the project requires CGO, a different build/runtime strategy is needed.
4. `COPY --from=build` copies only the binary into the runtime stage; the Go toolchain and module cache are left behind.
5. `USER 65532:65532` sets a non-root UID/GID. The container still needs appropriate filesystem and network permissions.
6. The runtime base has no standard shell. Verify how logs, health, and TLS will be observed before moving to production.

**Compatibility is a prerequisite:** this example builds only when the code and dependencies support CGO disabled and provide `./cmd/server`. If the app uses C libraries, plugins, or specific runtime files, revisit the runtime stage and `COPY` contents.

### 7.2 Which target stage does `FROM` produce?

When a Dockerfile has multiple stages, the default output is typically the **final stage**. You can build a specific named stage for debugging or running tests:

```bash
docker build --target build -t example-go:build .
docker build -t example-go:runtime .
```

This example only makes sense in a directory with an appropriate Dockerfile and Go source code. If targeting `build`, the output may still include the compiler and source; **do not accidentally release a build stage as a runtime image**.

### 7.3 Why not force every stage onto the same base?

A build stage often needs compilers, headers, git, package tooling, or test utilities. A runtime stage needs far less: binaries, runtime libraries, certificates, and genuinely required configuration files.

If you force a minimal image across **all stages**, you may spend huge amounts of time reinstalling toolchains. If you keep the large build image as the runtime image, you ship compilers and unnecessary tools into production releases. Multi-stage builds separate these two optimizations cleanly.

## 8. Multi-platform: avoiding architecture mismatch errors

An image built for `linux/amd64` will not necessarily run on `linux/arm64` without support or appropriate emulation. Common errors include `exec format error` or the registry reporting no manifest for the requested platform.

Inspect platforms advertised by a registry reference when Buildx is available:

```bash
docker buildx imagetools inspect python:3.13-slim-bookworm
```

When building:

```bash
docker buildx build --platform linux/amd64 -t example-app:amd64 .
```

The example command requires a valid Dockerfile and source in the current directory. Buildx output scope depends on the driver/builder and `--load`/`--push` flags; **do not assume** every builder automatically loads images into the local Docker Engine after building.

### 8.1 `FROM --platform`: when to set it?

Example using automatic platform variables:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
ARG TARGETOS
ARG TARGETARCH
```

In the build stage, the toolchain runs on `BUILDPLATFORM` and can produce artifacts for `TARGETPLATFORM` via `TARGETOS`/`TARGETARCH`. In the runtime stage, the platform is typically selected by `docker buildx build --platform ...`, unless there is a genuine reason to fix it.

**Avoid hardcoding `FROM --platform=linux/amd64` across every stage** if you need multi-platform releases; doing so can force a single-architecture image, breaking or complicating cross-platform builds.

### 8.2 Multi-platform builds and limitations

Example command pushing a multi-platform image to a private registry when CI has permissions and a supporting builder:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push \
  -t registry.example.com/team/example-app:1.0 .
```

`registry.example.com` and the app name are **illustrative placeholders**. Do not run this command without a registry, push permissions, and a version-control workflow.

For a multi-platform build to succeed, matching base images must exist for each platform, the toolchain must support cross-compilation or emulation/native builders, and all runtime dependencies/binaries must match the output architecture.

## 9. How can `ARG` affect `FROM`?

A Dockerfile allows declaring `ARG` **before `FROM`** to parameterize base image selection:

```dockerfile
ARG PYTHON_VERSION=3.13
FROM python:${PYTHON_VERSION}-slim-bookworm AS runtime

WORKDIR /app
COPY app.py .
CMD ["python", "app.py"]
```

Override at build time:

```bash
docker build --build-arg PYTHON_VERSION=3.13 -t example-python:demo .
```

**Three points to note:**

- An `ARG` before `FROM` is in global scope for resolving `FROM`; to use that value in `RUN` instructions after `FROM`, you typically need to redeclare `ARG PYTHON_VERSION` inside the stage.
- Using `ARG` to swap image versions must not turn CI into arbitrary image selection. Values must be controlled, validated, and approved like dependencies.
- Never put secrets in `ARG`. Build args can appear in metadata, logs, or build history depending on usage.

`ARG` enables Dockerfile reuse, but reproducibility still depends on pinning specific base images, dependency versions, and deterministic build operations.

## 10. Choosing trusted images and managing patch lifecycles

### 10.1 Verify the source and maintainer

Before adopting a base image, check:

1. Is the **registry** approved by your organization?
2. Is the **publisher/namespace** the expected vendor or maintainer?
3. Does the image have a release policy, support lifecycle, security advisories, and update guidelines?
4. Is there build provenance, signature, attestation, or SBOM evidence where required by policy?
5. Does the image provide variants for your target deployment platforms?
6. Has the base image been evaluated for application compatibility and scanned in the pipeline?

A name that looks "official" is not enough for trust: registries can host spoofed repositories or typosquatted names. Verify the **exact repository and publisher**, not just an appealing tag.

### 10.2 Digest pinning and update plans

Two goals must be pursued together:

- **Reproducibility:** identical build inputs must reference the exact controlled base image version. Digest pinning prevents unexpected changes when tags are overwritten.
- **Security maintenance:** digests do not update themselves; to receive security patches, you need a workflow to detect new releases, verify them, bump digests, build, test, and deploy.

Therefore, pinning digests without updating leaves applications increasingly outdated. Conversely, always tracking mutable tags without testing can introduce regressions.

Common lifecycle loop:

```mermaid
flowchart LR
  V["Choose source and version"] --> P["Verify tag, digest, and platform"]
  P --> B["Build application image"]
  B --> S["Scan CVEs / check SBOM and provenance"]
  S --> T["Functional, integration, and compatibility tests"]
  T --> R["Release, deploy, and observe"]
  R --> U["Monitor upstream patches"]
  U --> P
```

Do not rely solely on raw CVE counts from a scanner: evaluate severity, exploitability, whether the affected package is actually used, patch availability, and workload impact.

### 10.3 `--pull`, caching, and patches

When using an unpinned tag, the builder may reuse a previously cached base image or metadata. To check for a newer version from the registry:

```bash
docker build --pull -t example-app:refreshed .
```

The `--pull` flag checks for/fetches a newer base image when available; it **does not** fix vulnerable dependencies in application code, nor does it replace a pinned digest with different content.

Notes:

- `--no-cache` bypasses the cache for eligible build steps, but **does not replace `--pull`** for updating base images.
- When a base image changes, dependent steps may need to rebuild, increasing CI duration—which is necessary for patching.
- BuildKit/buildx supports multiple cache backends; know which builder and cache source are active.
- In pipelines with strict reproducibility requirements, manage digest updates explicitly before building rather than relying on mutable tags.

### 10.4 Restricting secrets and runtime privileges

Do not place tokens, passwords, or private keys into `ARG`/`ENV` in a Dockerfile assuming they become "secret" after the image is built. With BuildKit, use appropriate secret/SSH mounts for build steps needing authentication.

Configure `USER` in the runtime stage following least privilege, granting only genuinely needed directories, ports, and capabilities. Even if the base image defines a non-root user, verify `COPY` operations, file permissions, writable directories, and application startup.

## 11. Hands-on: selecting and evaluating base images for a simple Python app

**Goal:** use a minimal program to observe the Python version, base distro, architecture, and image metadata. Run this in a dedicated test directory on a Docker Engine with permission to build/pull images.

### Step 1 — Prepare source files

Create a lab directory containing these two files.

File `app.py`:

```python
import os
import platform
import ssl
import sys

print("Python:", sys.version.split()[0])
print("Platform:", platform.system(), platform.machine())
print("UID:", os.getuid() if hasattr(os, "getuid") else "not available")
print("OpenSSL:", ssl.OPENSSL_VERSION)
```

File `Dockerfile`:

```dockerfile
FROM python:3.13-slim-bookworm
WORKDIR /app
COPY app.py .
USER 65532:65532
CMD ["python", "app.py"]
```

This is a learning example, not a guarantee that this tag version will be maintained indefinitely. In real applications, choose a supported runtime and review digests and organizational security policies.

### Step 2 — Build and run

In the directory containing both files:

```bash
docker context show
docker build --pull -t base-image-lab-002:slim .
docker run --rm base-image-lab-002:slim
```

Expected output prints the Python version, OS, CPU architecture, container runtime UID, and OpenSSL version. `USER 65532:65532` runs the program under a numeric UID/GID instead of root. If an image and app need to write files, prepare mounts or directories with appropriate permissions.

### Step 3 — Inspect metadata and image history

```bash
docker image ls base-image-lab-002
docker image inspect base-image-lab-002:slim
docker image history base-image-lab-002:slim
```

In the metadata, locate `Os`, `Architecture`, `Config.User`, `Config.Cmd`, and layer/digest information if stored by the Engine. Note: `docker image history` shows instruction/layer history with metadata, and is not an exhaustive inventory of every package inside the image.

To inspect architecture support in the registry, if Buildx is available:

```bash
docker buildx imagetools inspect python:3.13-slim-bookworm
```

Check the platforms advertised by the registry. If your application deploys to ARM64 but the registry lacks an appropriate manifest, change the base image or prepare a runtime build workflow for the target platform.

### Step 4 — Test an alternative in a controlled way

Change **only** the `FROM` line of the Dockerfile to:

```dockerfile
FROM python:3.13-alpine
```

Then build with a new tag:

```bash
docker build --pull -t base-image-lab-002:alpine .
docker run --rm base-image-lab-002:alpine
docker image ls base-image-lab-002
```

For this pure-Python script, both images run successfully. This result **does not prove** that all native dependencies of a real project will work on Alpine. To finalize a choice, run your real application's dependency installation and compatibility test suite.

Compare metrics: size reported by Docker, build time, native dependency needs, OpenSSL version, and publisher source. Avoid finalizing a choice based solely on image size from a single trial.

### Step 5 — Summary and scoped cleanup

```bash
docker image rm base-image-lab-002:slim base-image-lab-002:alpine
```

This removes only the lab-created images when no containers still reference them; pulled base images may remain in the Engine. If an error indicates an image is in use by a container, inspect the related container first rather than rushing to `docker system prune`.

**Post-lab self-assessment questions:**

1. What runtime did `FROM` provide that `app.py` needed?
2. What effect does `USER 65532:65532` have? Does it guarantee the image has no vulnerabilities?
3. Why can a small `python:3.13-alpine` image increase build cost when native dependencies are present?
4. If the Python version output matches, are the two images guaranteed to share the same libc/OS packages?
5. When a CI team wants reproducible builds on both AMD64 and ARM64, what else should they check?

## 12. Common pitfalls and fixes

| Symptom | Possible base-image cause | How to check |
| --- | --- | --- |
| Build reports `manifest unknown` or `not found` | Wrong tag/repository, deleted image, or missing registry credentials | Verify registry, repository, tag/digest, and login |
| `no matching manifest for linux/arm64` | Base image lacks support for the selected platform | Run `docker buildx imagetools inspect`; choose matching base or platform |
| Container fails with `exec format error` | Binary CPU/OS architecture differs from target | Check `Architecture`, `Os`, `GOARCH`/cross-compile, and output stage |
| Binary exists but fails at runtime with `no such file or directory` | Missing dynamic loader/interpreter or shebang path in minimal image | Inspect dynamic linking in build/debug stage; pick a runtime base with required libraries |
| Native Python packages install slowly on Alpine | Missing musl-compatible wheels, forcing source compilation | Measure build time, check musllinux wheels, consider Debian slim |
| TLS requests fail certificate verification | Overly minimal image lacks CAs or has misconfigured trust store | Check CA certificates, system clock, TLS chain, and cert paths |
| `docker exec container sh` fails | Distroless/scratch runtime image has no shell | Debug in build/debug image or use appropriate external observability tools |
| Non-root app cannot write files | Directory permissions mismatch UID/GID | Check `USER`, `COPY --chown`, mount permissions, and writable paths |
| Scanner finds CVEs even with pinned digest | Digest locks content; it does not auto-apply patches | Monitor advisories, update digest, rebuild/test/redeploy |
| App uses more memory than expected despite small image | Disk image size does not equal runtime RAM | Monitor `docker stats`, limits, heap, memory leaks |
| Tag updated but runtime still runs old version | Image wasn't pulled/rebuilt/deployed, old container wasn't replaced | Verify image ID/digest, rebuild and recreate container |
| High build time across many `RUN` steps | Cache invalidation, heavy dependencies, or weak layer strategy | Order `COPY` stably, `.dockerignore`, controlled BuildKit cache |
| Build fails on runtime stage with `RUN apt-get` | Distroless/scratch lacks shell/package manager | Install dependencies in build stage, copy artifacts, or pick compatible runtime base |

If errors involve the Engine/registry, check `docker context show`, `docker version`, and registry connectivity before editing the Dockerfile. If errors only appear at container runtime, inspect `docker logs`, `docker inspect`, exit codes, and image/runtime attributes.

## 13. Decision workflow before locking a base image

You can apply the following workflow per application:

1. **Lock runtime requirements:** language version, OS, CPU architecture, dynamic libraries, CAs, timezone, locale, fonts, system tools.
2. **Identify trusted sources:** registry/publisher, support lifecycle, patches, provenance evidence, license policy.
3. **Select candidate bases:** Debian/Ubuntu slim, Alpine, distroless/chiseled, or scratch depending on workload.
4. **Separate build from runtime:** use multi-stage builds so compilers/toolchains stay out of the final image if unneeded.
5. **Test builds on target platforms:** run CI for target CPU/OS, especially ARM64 and native extensions.
6. **Verify runtime behavior:** run non-root when possible, test filesystem, DNS, TLS, graceful shutdown, healthchecks, logging.
7. **Evaluate security:** dependency/image scanning, SBOM, signatures/provenance per policy, and runtime privileges.
8. **Evaluate operations:** size, pull/build times, cache footprint, debugging tools, and incident response plan.
9. **Pin release:** manage verified tags/digests, record versions, and preserve build provenance.
10. **Track updates:** when upstream releases patches, update in a controlled manner, re-run tests, and publish a new image.

A team might choose Debian slim for a Python service with native modules, while choosing distroless static for a statically compiled Go service. **That is not a contradiction**: the criteria are compatibility, security, and total operational cost for each workload—not a one-size-fits-all slogan.

## 14. Self-check questions

1. **What is `FROM` used for?** Specifying the base image or starting stage of a build stage; it does not directly run a container.
2. **Can a Dockerfile have multiple `FROM` instructions?** Yes. Each `FROM` begins a new stage; multi-stage builds separate build and runtime.
3. **Does `FROM scratch` provide a shell and package manager?** No. `scratch` represents an initially empty filesystem.
4. **Why is the `latest` tag unsuitable for pinning releases?** Tags can move to changing content and make no guarantee about freshness or security.
5. **Is digest pinning alone enough to ensure an image is secure?** No. You still need source verification, scanning, update policies, and testing.
6. **Which technical difference between Alpine and Debian slim commonly breaks native dependencies?** Alpine uses musl, whereas Debian typically uses glibc.
7. **What is the main advantage and trade-off of distroless images?** Leaner runtime with fewer tools; harder to use a shell/package manager for live in-place debugging.
8. **Can a Go application using CGO and dynamic libraries be moved straight to `scratch`?** Not by default; all dependencies and dynamic loaders must be verified.
9. **What does `FROM --platform=$BUILDPLATFORM` typically help with in Go multi-stage builds?** Running the compiler on the builder's architecture while cross-compiling for the target.
10. **Does replacing `FROM` with a new image change currently running containers?** No. You must build a new image and deploy/recreate containers.
11. **Does `docker build --no-cache` replace updating the base image?** No; you must account for how base images are fetched, `--pull`, and digest pinning.
12. **Should a base image be judged strictly by MB, or by which criteria?** Runtime compatibility, source trust, support, security, platform, operations, performance, and appropriate size.
13. **Why keep build toolchains out of runtime images when unused?** They increase distribution/maintenance overhead and can expand the attack surface.
14. **If a base image supports AMD64, is ARM64 support guaranteed?** No. Inspect the manifest/index and test builds on the target platform.

**Remember:** `FROM` defines the foundation for a Docker build stage. Choosing the right base image balances **runtime compatibility, source trust, patchability, security, operability, and size**. Multi-stage builds, digest control, platform checks, and continuous update workflows make Docker images easier to deploy without sacrificing application correctness.
